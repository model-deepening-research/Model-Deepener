"""Tests for the import adaptation flag."""
import os
import pickle
import tempfile
import unittest
from pathlib import Path

from src.basemlm.basemlm_model import BaseMlmModel
from src.importers.plantuml_import.plantuml_importer import PlantUmlImporter
from src.importers.ecore_import.ecore_importer import EcoreImporter
from src.importers.xmi_import.xmi_importer import XmiImporter
from src.object_database.storage import FileStorage
from src.importers.import_report import ImportAdaptation, ImportReport, StructureProblem, UNKNOWN_PARENT


class AdaptationFlagTests(unittest.TestCase):
    """Check report flags and stored models."""

    def test_serious_and_informational_report_entries(self) -> None:
        serious = ["DataType", "Unresolved type", "Unknown type", "Unresolved reference",
                   "Unresolved generalization", "Unresolved association end", "Unresolved association type",
                   "Invalid association", "Invalid multiplicity", "Composition whole end", "Constraint not exported",
                   "Attribute without type", "Missing type", "Attribute multiplicity", "Array multiplicity"]
        informational = ["Operation skipped", "Operations skipped", "Interface", "Folder",
                         "Datatype mapped to predefined"]
        for kind in serious + informational:
            with self.subTest(kind=kind):
                report = ImportReport()
                report.add_adaptation(ImportAdaptation(kind, "", kind))
                self.assertTrue(report.has_problems())
                self.assertEqual(report.has_serious_problems(), kind in serious)
        for description, expected in [("EDataType 'm/Money' is represented as String when used.", False),
                                      ("EDataType 'm/Size' is represented as Integer when used.", False),
                                      ("Attribute 'A.price': EDataType '#//Money' replaced by String.", True)]:
            report = ImportReport()
            report.add_adaptation(ImportAdaptation("EDataType", "", description))
            self.assertEqual(report.has_serious_problems(), expected)
        report = ImportReport()
        report.add_structure_problem(StructureProblem(UNKNOWN_PARENT, "A", "", "B"))
        self.assertTrue(report.has_serious_problems())

    def test_legacy_model_and_pickle(self) -> None:
        model = BaseMlmModel()
        del model.is_adapted
        self.assertFalse(model.get_is_adapted())
        model.set_is_adapted(True)
        self.assertTrue(pickle.loads(pickle.dumps(model)).get_is_adapted())
        with tempfile.TemporaryDirectory() as directory:
            storage = FileStorage(str(Path(directory, 'database.pkl')))
            storage.save({'model': model})
            self.assertTrue(storage.load()['model'].get_is_adapted())

    def test_renaming_alone_does_not_set_flag(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, 'names.txt')
            path.write_text('@startuml\nclass Person {\nString Name\n}\n@enduml\n', encoding='utf-8')
            model, report = PlantUmlImporter().import_file(str(path))
            self.assertFalse(report.has_problems())
            self.assertFalse(model.get_is_adapted())
            self.assertEqual(model.get_all_flat_classes()[0].get_regular_attributes()[0].get_name(), 'name')

    def test_skipped_operation_is_informational(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, 'operation.txt')
            path.write_text('@startuml\nclass Person {\n+run()\n}\n@enduml\n', encoding='utf-8')
            model, report = PlantUmlImporter().import_file(str(path))
            self.assertTrue(report.has_problems())
            self.assertFalse(model.get_is_adapted())

    def test_constructor_and_direct_import_set_flag(self) -> None:
        path = os.path.join('models', 'plantuml', 'TransportCompany.txt')
        model = BaseMlmModel(path)
        self.assertTrue(model.get_is_adapted())
        model.set_is_adapted(False)
        report = PlantUmlImporter().import_into(model, path)
        self.assertEqual(model.get_is_adapted(), report.has_serious_problems())
        self.assertTrue(model.get_is_adapted())


class AttributeMultiplicityFlagTests(unittest.TestCase):
    """0..1 is kept; any other specified attribute multiplicity becomes 1..1 and marks the model as adapted."""

    def _import(self, importer, file_name: str, text: str):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, file_name)
            path.write_text(text, encoding='utf-8')
            return importer.import_file(str(path))

    @staticmethod
    def _kinds(report) -> list:
        return [adaptation.get_problem_type() for adaptation in report.get_adaptations()]

    @staticmethod
    def _bounds(model, class_name: str, attribute_name: str) -> tuple:
        owner = next(obj for obj in model.get_objects() if obj.get_name() == class_name)
        attribute = next(attr for attr in owner.get_regular_attributes() if attr.get_name() == attribute_name)
        return attribute.multiplicity.get_lower_bound(), attribute.multiplicity.get_upper_bound()

    def test_plantuml_array_and_enum_relation(self) -> None:
        model, report = self._import(PlantUmlImporter(), 'array.txt',
                                     '@startuml\nclass A {\ntags : String[]\n}\n@enduml\n')
        self.assertTrue(model.get_is_adapted())
        model, report = self._import(PlantUmlImporter(), 'enum.txt',
                                     '@startuml\nenum Color {\nRED\n}\nclass Car\n'
                                     'Car --> "0..*" Color : paint\n@enduml\n')
        self.assertIn('Attribute multiplicity', self._kinds(report))
        self.assertTrue(model.get_is_adapted())
        self.assertEqual(self._bounds(model, 'Car', 'paint'), (1, 1))
        model, report = self._import(PlantUmlImporter(), 'enum_optional.txt',
                                     '@startuml\nenum Color {\nRED\n}\nclass Car\n'
                                     'Car --> "0..1" Color : paint\n@enduml\n')
        self.assertFalse(model.get_is_adapted())
        self.assertEqual(self._bounds(model, 'Car', 'paint'), (0, 1))
        model, report = self._import(PlantUmlImporter(), 'enum_one.txt',
                                     '@startuml\nenum Color {\nRED\n}\nclass Car\n'
                                     'Car --> "1" Color : paint\n@enduml\n')
        self.assertFalse(model.get_is_adapted())

    def test_xmi_attribute_bounds(self) -> None:
        def xmi(bounds: str) -> str:
            return ('<?xml version="1.0" encoding="UTF-8"?>'
                    '<uml:Model xmi:version="20131001" xmlns:xmi="http://www.omg.org/spec/XMI/20131001" '
                    'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
                    'xmlns:uml="http://www.eclipse.org/uml2/5.0.0/UML" xmi:id="m" name="M">'
                    '<packagedElement xsi:type="uml:Class" xmi:id="c" name="A">'
                    '<ownedAttribute xmi:id="a" name="tags"><type xsi:type="uml:PrimitiveType" '
                    'href="pathmap://UML_LIBRARIES/UMLPrimitiveTypes.library.uml#String"/>'
                    f'{bounds}</ownedAttribute>'
                    '</packagedElement></uml:Model>')
        for bounds, adapted, expected in [
                ('', False, (1, 1)),
                ('<lowerValue xsi:type="uml:LiteralInteger" xmi:id="l" value="1"/>'
                 '<upperValue xsi:type="uml:LiteralUnlimitedNatural" xmi:id="u" value="1"/>', False, (1, 1)),
                ('<lowerValue xsi:type="uml:LiteralInteger" xmi:id="l"/>'
                 '<upperValue xsi:type="uml:LiteralUnlimitedNatural" xmi:id="u" value="1"/>', False, (0, 1)),
                ('<upperValue xsi:type="uml:LiteralUnlimitedNatural" xmi:id="u" value="*"/>', True, (1, 1))]:
            with self.subTest(bounds=bounds):
                model, report = self._import(XmiImporter(), 'm.xmi', xmi(bounds))
                self.assertEqual('Attribute multiplicity' in self._kinds(report), adapted)
                self.assertEqual(model.get_is_adapted(), adapted)
                self.assertEqual(self._bounds(model, 'A', 'tags'), expected)

    def test_ecore_attribute_bounds(self) -> None:
        def ecore(bounds: str) -> str:
            return ('<?xml version="1.0" encoding="UTF-8"?>'
                    '<ecore:EPackage xmi:version="2.0" xmlns:xmi="http://www.omg.org/XMI" '
                    'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
                    'xmlns:ecore="http://www.eclipse.org/emf/2002/Ecore" name="m">'
                    '<eClassifiers xsi:type="ecore:EClass" name="A">'
                    f'<eStructuralFeatures xsi:type="ecore:EAttribute" name="tags" {bounds} '
                    'eType="ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EString"/>'
                    '</eClassifiers></ecore:EPackage>')
        for bounds, adapted, expected in [('', False, (0, 1)), ('lowerBound="1"', False, (1, 1)),
                                          ('lowerBound="0" upperBound="1"', False, (0, 1)),
                                          ('upperBound="-1"', True, (1, 1))]:
            with self.subTest(bounds=bounds):
                model, report = self._import(EcoreImporter(), 'm.ecore', ecore(bounds))
                self.assertEqual('Attribute multiplicity' in self._kinds(report), adapted)
                self.assertEqual(model.get_is_adapted(), adapted)
                self.assertEqual(self._bounds(model, 'A', 'tags'), expected)


if __name__ == '__main__':
    unittest.main()
