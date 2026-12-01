"""Simple representation of a PlantUML class diagram, used between reading, rewriting and writing XML."""
import re
from typing import Dict, List, Optional, Tuple

from src.importers.import_report import ImportAdaptation

INVALID_MULTIPLICITY = "Invalid multiplicity"
ATTRIBUTE_WITHOUT_TYPE = "Attribute without type"
ATTRIBUTE_MULTIPLICITY = "Attribute multiplicity"
INTERFACE_SKIPPED = "Interface skipped"
INTERFACE_RELATIONSHIP = "Interface relationship skipped"
INTERFACE_TYPE = "Interface type"
UNKNOWN_TYPE = "Unknown type"
MISSING_MULTIPLICITY = "Missing multiplicity"
COMPOSITION_WHOLE_END = "Composition whole end"
ASSOCIATION_CLASS = "Association class"
N_ARY_ASSOCIATION = "N-ary association"
CONSTRAINT_NOT_EXPORTED = "Constraint not exported"
ATTRIBUTE_ALREADY_ASSOCIATION = "Attribute already represented by association"
NOT_UNDERSTOOD = "Line not understood"

MANY = -1

# Recognizes everything that is not a letter, digit or underscore, for example the space in: part of
NON_WORD_PATTERN = re.compile(r"\W+")


def to_identifier(text: str) -> str:
    """Turn a text like part of or hasCoach > into a valid name, here part_of and hasCoach."""
    return NON_WORD_PATTERN.sub("_", text).strip("_")


def lower_first(text: str) -> str:
    """Return the text with a small first letter, because role names start in lower case."""
    return text[:1].lower() + text[1:]


class UmlMultiplicity:
    """A multiplicity such as 1, 0..1 or 0..*. The upper bound MANY stands for many (*)."""

    def __init__(self, lower: int, upper: int) -> None:
        """Remember the two bounds. They do not change afterwards, so a multiplicity can be shared."""
        self._lower = lower
        self._upper = upper

    def get_lower(self) -> int:
        """Return the lower bound, so the normalizer and XML writer can validate or serialize the declared bounds."""
        return self._lower

    def get_upper(self) -> int:
        """Return the upper bound, which is MANY for *, so the normalizer and XML writer can validate or serialize the declared bounds."""
        return self._upper

    def is_at_most_one(self) -> bool:
        """Return True if the upper bound is 0 or 1, so the normalizer and XML writer can validate or serialize the declared bounds."""
        return self._upper in (0, 1)

    def get_text(self) -> str:
        """Return the multiplicity as it is written in PlantUML, so the normalizer and XML writer can validate or serialize the declared bounds."""
        if self._upper == MANY:
            upper_text = "*"
        else:
            upper_text = str(self._upper)
        if self._lower == self._upper:
            return upper_text
        return f"{self._lower}..{upper_text}"


EXACTLY_ONE = UmlMultiplicity(1, 1)
ZERO_TO_ONE = UmlMultiplicity(0, 1)
ZERO_TO_MANY = UmlMultiplicity(0, MANY)


class UmlAttribute:
    """An attribute of a class, for example String name."""

    def __init__(self, name: str, type_name: str, multiplicity: UmlMultiplicity) -> None:
        """Remember the name, the type as written in PlantUML, and the multiplicity."""
        self._name = name
        self._type_name = type_name
        self._multiplicity = multiplicity

    def get_name(self) -> str:
        """Return the name of the attribute, so normalization can resolve the property type and the writer can describe its values."""
        return self._name

    def get_type_name(self) -> str:
        """Return the type as it is written in PlantUML, for example String, so normalization can resolve the property type and the writer can describe its values."""
        return self._type_name

    def get_multiplicity(self) -> UmlMultiplicity:
        """Return how many values the attribute can hold, so normalization can resolve the property type and the writer can describe its values."""
        return self._multiplicity


class UmlParameter:
    """A parameter of an operation. A single word has no type yet, because it can also be a type name."""

    def __init__(self, name: str, type_name: Optional[str]) -> None:
        """Remember the name and the type. The type is None if only one word was written."""
        self._name = name
        self._type_name = type_name

    def get_name(self) -> str:
        """Return the name of the parameter, so the XML writer can construct the operation signature."""
        return self._name

    def get_type_name(self) -> Optional[str]:
        """Return the type, or None if the parameter is a single word, so the XML writer can construct the operation signature."""
        return self._type_name


class UmlOperation:
    """An operation of a class. PlantUML only provides the signature."""

    def __init__(self, name: str, parameters: List[UmlParameter], return_type: Optional[str]) -> None:
        """Remember the signature of the operation."""
        self._name = name
        self._parameters = list(parameters)
        self._return_type = return_type

    def get_name(self) -> str:
        """Return the name of the operation, so the XML writer can preserve the declared operation signature."""
        return self._name

    def get_parameters(self) -> List[UmlParameter]:
        """Return a copy of the parameter list, so that only the operation can change its list."""
        return list(self._parameters)

    def get_return_type(self) -> Optional[str]:
        """Return the type of the result, or None if no type was written, so the XML writer can preserve the declared operation signature."""
        return self._return_type


class UmlClass:
    """A class with attributes, operations and parent classes."""

    def __init__(self, name: str) -> None:
        """Create a concrete class without attributes, operations and parent."""
        self._name = name
        self._is_abstract = False
        self._attributes: List[UmlAttribute] = []
        self._operations: List[UmlOperation] = []
        self._skipped_operations: List[str] = []
        self._parents: List[str] = []

    def get_name(self) -> str:
        """Return the name of the class, so normalization and XML output can resolve this class and its members."""
        return self._name

    def is_abstract(self) -> bool:
        """Return True if the class is abstract, so normalization and XML output can resolve this class and its members."""
        return self._is_abstract

    def set_abstract(self, is_abstract: bool) -> None:
        """Record whether instances of this class are forbidden so the XML writer preserves that restriction."""
        self._is_abstract = is_abstract

    def get_attributes(self) -> List[UmlAttribute]:
        """Return a copy of the attributes, so that a loop over them can remove an attribute safely."""
        return list(self._attributes)

    def add_attribute(self, attribute: UmlAttribute) -> None:
        """Keep a parsed property in declaration order for later type conversion and XML output."""
        self._attributes.append(attribute)

    def remove_attribute(self, attribute: UmlAttribute) -> None:
        """Discard a property after its meaning has been transferred to an association."""
        self._attributes.remove(attribute)

    def add_skipped_operation(self, signature: str) -> None:
        """Record a skipped operation signature."""
        self._skipped_operations.append(signature)

    def get_skipped_operations(self) -> List[str]:
        """Return the skipped operation signatures."""
        return list(self._skipped_operations)

    def get_operations(self) -> List[UmlOperation]:
        """Return a copy of the operations, so that only the class can change its list."""
        return list(self._operations)

    def add_operation(self, operation: UmlOperation) -> None:
        """Keep an operation signature in declaration order for XML output."""
        self._operations.append(operation)

    def get_parents(self) -> List[str]:
        """Return the names of all parent classes."""
        return list(self._parents)

    def add_parent(self, parent: str) -> None:
        """Add a parent once, preserving declaration order."""
        if parent not in self._parents:
            self._parents.append(parent)


class UmlEnum:
    """An enumeration with its literals."""

    def __init__(self, name: str) -> None:
        """Create an enumeration without literals."""
        self._name = name
        self._literals: List[str] = []

    def get_name(self) -> str:
        """Return the name of the enumeration, so type resolution and XML output can preserve the declared enumeration."""
        return self._name

    def get_literals(self) -> List[str]:
        """Return a copy of the literals, so that only the enumeration can change its list."""
        return list(self._literals)

    def add_literal(self, literal: str) -> None:
        """Add a literal at the end of the enumeration, so type resolution and XML output can preserve the declared enumeration."""
        self._literals.append(literal)


class UmlAssociation:
    """A binary association between two classes.

    The source multiplicity is written at the source class and the target multiplicity at the
    target class. The target role is the name under which the source reaches the target, and the
    source role is the name under which the target reaches the source.
    """

    def __init__(self, source: str, target: str, source_multiplicity: Optional[UmlMultiplicity],
                 target_multiplicity: Optional[UmlMultiplicity], name: Optional[str] = None) -> None:
        """Create an association that can be navigated in both directions and has no role names yet."""
        self._source = source
        self._target = target
        self._source_multiplicity = source_multiplicity
        self._target_multiplicity = target_multiplicity
        self._name = name
        self._name_generated = name is None
        self._source_role_generated = False
        self._target_role_generated = False
        self._source_role: Optional[str] = None
        self._target_role: Optional[str] = None
        self._source_navigable = True
        self._target_navigable = True

    def mark_name_generated(self) -> None:
        """Mark the association name as generated during import."""
        self._name_generated = True

    def is_name_generated(self) -> bool:
        """Return whether the association name was generated."""
        return self._name_generated

    def mark_source_role_generated(self) -> None:
        """Mark the source role as generated during normalization."""
        self._source_role_generated = True

    def mark_target_role_generated(self) -> None:
        """Mark the target role as generated during normalization."""
        self._target_role_generated = True

    def is_source_role_generated(self) -> bool:
        """Return whether the source role was generated."""
        return self._source_role_generated

    def is_target_role_generated(self) -> bool:
        """Return whether the target role was generated."""
        return self._target_role_generated

    def get_source(self) -> str:
        """Return the name of the source class, so normalization and XML output can preserve the relationship ends and navigation."""
        return self._source

    def get_target(self) -> str:
        """Return the name of the target class, so normalization and XML output can preserve the relationship ends and navigation."""
        return self._target

    def get_source_multiplicity(self) -> Optional[UmlMultiplicity]:
        """Return the multiplicity at the source class, or None if nothing was written, so normalization and XML output can preserve the relationship ends and navigation."""
        return self._source_multiplicity

    def set_source_multiplicity(self, multiplicity: UmlMultiplicity) -> None:
        """Set the multiplicity at the source class, so normalization and XML output can preserve the relationship ends and navigation."""
        self._source_multiplicity = multiplicity

    def get_target_multiplicity(self) -> Optional[UmlMultiplicity]:
        """Return the multiplicity at the target class, or None if nothing was written, so normalization and XML output can preserve the relationship ends and navigation."""
        return self._target_multiplicity

    def set_target_multiplicity(self, multiplicity: UmlMultiplicity) -> None:
        """Set the multiplicity at the target class, so normalization and XML output can preserve the relationship ends and navigation."""
        self._target_multiplicity = multiplicity

    def get_name(self) -> Optional[str]:
        """Return the name of the association, or None if it has none, so normalization and XML output can preserve the relationship ends and navigation."""
        return self._name

    def get_source_role(self) -> Optional[str]:
        """Return the name under which the target reaches the source, so normalization and XML output can preserve the relationship ends and navigation."""
        return self._source_role

    def set_source_role(self, role: str) -> None:
        """Set the name under which the target reaches the source, so normalization and XML output can preserve the relationship ends and navigation."""
        self._source_role = role

    def get_target_role(self) -> Optional[str]:
        """Return the name under which the source reaches the target, so normalization and XML output can preserve the relationship ends and navigation."""
        return self._target_role

    def set_target_role(self, role: str) -> None:
        """Set the name under which the source reaches the target, so normalization and XML output can preserve the relationship ends and navigation."""
        self._target_role = role

    def is_source_navigable(self) -> bool:
        """Return True if the source can be reached from the target, so normalization and XML output can preserve the relationship ends and navigation."""
        return self._source_navigable

    def is_target_navigable(self) -> bool:
        """Return True if the target can be reached from the source, so normalization and XML output can preserve the relationship ends and navigation."""
        return self._target_navigable

    def set_navigability(self, source_navigable: bool, target_navigable: bool) -> None:
        """Set in which directions the association can be navigated, so normalization and XML output can preserve the relationship ends and navigation."""
        self._source_navigable = source_navigable
        self._target_navigable = target_navigable

    def connects(self, class_a: str, class_b: str) -> bool:
        """Return True if the association links the two classes, in any direction."""
        return {self._source, self._target} == {class_a, class_b}


class RawRelation:
    """One relation line exactly as written in PlantUML."""

    def __init__(self, left: str, left_multiplicity: Optional[str], arrow: str,
                 right_multiplicity: Optional[str], right: str, label: Optional[str]) -> None:
        """Remember the parts of the line A "1" *-- "0..*" B : label."""
        self._left = left
        self._left_multiplicity = left_multiplicity
        self._arrow = arrow
        self._right_multiplicity = right_multiplicity
        self._right = right
        self._label = label

    def get_left(self) -> str:
        """Return the name on the left side of the arrow, so the normalizer can apply the rule matching the original relationship syntax."""
        return self._left

    def get_left_multiplicity(self) -> Optional[str]:
        """Return the multiplicity text on the left side, or None if nothing was written, so the normalizer can apply the rule matching the original relationship syntax."""
        return self._left_multiplicity

    def get_arrow(self) -> str:
        """Return the arrow, for example *-- or -->, so the normalizer can apply the rule matching the original relationship syntax."""
        return self._arrow

    def get_right_multiplicity(self) -> Optional[str]:
        """Return the multiplicity text on the right side, or None if nothing was written, so the normalizer can apply the rule matching the original relationship syntax."""
        return self._right_multiplicity

    def get_right(self) -> str:
        """Return the name on the right side of the arrow, so the normalizer can apply the rule matching the original relationship syntax."""
        return self._right

    def get_label(self) -> Optional[str]:
        """Return the text after the colon, or None if there is none, so the normalizer can apply the rule matching the original relationship syntax."""
        return self._label

    def is_generalization(self) -> bool:
        """Return True for an arrow with a triangle, such as <|-- or --|>, so the normalizer can apply the rule matching the original relationship syntax."""
        return "|" in self._arrow


class ClassDiagram:
    """The content of one diagram and the adaptations that reading and rewriting it made.

    The reader fills the classes, enums and the raw parts. The normalizer turns the raw parts
    into associations, attributes and parents.
    """

    def __init__(self, name: str) -> None:
        """Create an empty diagram. Classes and enums keep the order in which they were added."""
        self._name = name
        self._classes: Dict[str, UmlClass] = {}
        self._enums: Dict[str, UmlEnum] = {}
        self._associations: List[UmlAssociation] = []
        self._relations: List[RawRelation] = []
        self._association_classes: List[Tuple[str, str, str]] = []
        self._diamonds: List[str] = []
        self._notes: Dict[str, str] = {}
        self._interfaces: List[str] = []
        self._adaptations: List[ImportAdaptation] = []

    def get_name(self) -> str:
        """Return the name of the model, so the reader, normalizer and writer can share the diagram through its public interface."""
        return self._name

    def get_classes(self) -> List[UmlClass]:
        """Return all classes in the order in which they were added, so the reader, normalizer and writer can share the diagram through its public interface."""
        return list(self._classes.values())

    def has_class(self, name: str) -> bool:
        """Return True if there is a class with this name, so the reader, normalizer and writer can share the diagram through its public interface."""
        return name in self._classes

    def get_class(self, name: str) -> UmlClass:
        """Return the class with this name, which must exist, so the reader, normalizer and writer can share the diagram through its public interface."""
        return self._classes[name]

    def get_or_create_class(self, name: str) -> UmlClass:
        """Return the class with this name and create it if the diagram only uses it in a relation."""
        if name not in self._classes:
            self._classes[name] = UmlClass(name)
        return self._classes[name]

    def get_enums(self) -> List[UmlEnum]:
        """Return all enumerations in the order in which they were added, so the reader, normalizer and writer can share the diagram through its public interface."""
        return list(self._enums.values())

    def has_enum(self, name: str) -> bool:
        """Return True if there is an enumeration with this name, so the reader, normalizer and writer can share the diagram through its public interface."""
        return name in self._enums

    def add_enum(self, uml_enum: UmlEnum) -> None:
        """Add an enumeration. A second one with the same name replaces the first, so the reader, normalizer and writer can share the diagram through its public interface."""
        self._enums[uml_enum.get_name()] = uml_enum

    def get_associations(self) -> List[UmlAssociation]:
        """Return a copy of the associations, so that only the diagram can change its list."""
        return list(self._associations)

    def add_association(self, association: UmlAssociation) -> None:
        """Add an association at the end of the list, so the reader, normalizer and writer can share the diagram through its public interface."""
        self._associations.append(association)

    def remove_association(self, association: UmlAssociation) -> None:
        """Remove an association from the list."""
        self._associations.remove(association)

    def get_relations(self) -> List[RawRelation]:
        """Return a copy of the relation lines in the order of the text, so the reader, normalizer and writer can share the diagram through its public interface."""
        return list(self._relations)

    def add_relation(self, relation: RawRelation) -> None:
        """Add a relation line, so the reader, normalizer and writer can share the diagram through its public interface."""
        self._relations.append(relation)

    def get_association_classes(self) -> List[Tuple[str, str, str]]:
        """Return tuples of the association class and the two classes it connects, so the reader, normalizer and writer can share the diagram through its public interface."""
        return list(self._association_classes)

    def add_association_class(self, middle: str, end_a: str, end_b: str) -> None:
        """Add an association class and the two classes it connects, so the reader, normalizer and writer can share the diagram through its public interface."""
        self._association_classes.append((middle, end_a, end_b))

    def get_diamonds(self) -> List[str]:
        """Return a copy of the names of the n-ary diamonds, so the reader, normalizer and writer can share the diagram through its public interface."""
        return list(self._diamonds)

    def add_diamond(self, name: str) -> None:
        """Add the name of an n-ary diamond, so the reader, normalizer and writer can share the diagram through its public interface."""
        self._diamonds.append(name)

    def add_interface(self, name: str) -> None:
        """Remember the name of an interface, which is not imported, so references to it can be skipped."""
        if name not in self._interfaces:
            self._interfaces.append(name)

    def has_interface(self, name: str) -> bool:
        """Return True if an interface with this name was declared."""
        return name in self._interfaces

    def get_interfaces(self) -> List[str]:
        """Return the names of the declared interfaces in the order of their declaration."""
        return list(self._interfaces)

    def has_note(self, alias: str) -> bool:
        """Return True if there is a note with this alias, so the reader, normalizer and writer can share the diagram through its public interface."""
        return alias in self._notes

    def get_note_text(self, alias: str) -> str:
        """Return the text of the note with this alias, so the reader, normalizer and writer can share the diagram through its public interface."""
        return self._notes[alias]

    def add_note(self, alias: str, text: str) -> None:
        """Add a note. A second one with the same alias replaces the first, so the reader, normalizer and writer can share the diagram through its public interface."""
        self._notes[alias] = text

    def get_adaptations(self) -> List[ImportAdaptation]:
        """Return a copy of the adaptations in the order in which they are shown to the user, so the reader, normalizer and writer can share the diagram through its public interface."""
        return list(self._adaptations)

    def add_adaptation(self, problem_type: str, object_name: str, description: str) -> None:
        """Add a note for the user about something that was changed or left out, so the reader, normalizer and writer can share the diagram through its public interface."""
        self._adaptations.append(ImportAdaptation(problem_type, object_name, description))
