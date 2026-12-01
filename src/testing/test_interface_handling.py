"""Tests that interfaces and realizations are not imported from PlantUML, Ecore and XMI."""
import tempfile
import unittest
from pathlib import Path

from src.importers.ecore_import.ecore_importer import EcoreImporter
from src.importers.import_report import ImportAdaptation, ImportReport
from src.importers.plantuml_import.plantuml_importer import PlantUmlImporter
from src.importers.xmi_import.xmi_importer import XmiImporter

ECORE_HEAD = ('<?xml version="1.0" encoding="UTF-8"?>'
              '<ecore:EPackage xmi:version="2.0" xmlns:xmi="http://www.omg.org/XMI" '
              'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
              'xmlns:ecore="http://www.eclipse.org/emf/2002/Ecore" name="m">')
ECORE_TAIL = '</ecore:EPackage>'
XMI_HEAD = ('<?xml version="1.0" encoding="UTF-8"?>'
            '<uml:Model xmi:version="20131001" xmlns:xmi="http://www.omg.org/spec/XMI/20131001" '
            'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
            'xmlns:uml="http://www.eclipse.org/uml2/5.0.0/UML" xmi:id="m" name="M">')
XMI_TAIL = '</uml:Model>'
STRING = '<type xsi:type="uml:PrimitiveType" href="pathmap://UML_LIBRARIES/UMLPrimitiveTypes.library.uml#String"/>'


class InterfaceHandlingTests(unittest.TestCase):
    """Interfaces, realizations and relationships to interfaces leave no trace in the model."""

    def _import(self, importer, file_name: str, text: str):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, file_name)
            path.write_text(text, encoding='utf-8')
            return importer.import_file(str(path))

    @staticmethod
    def _kinds(report) -> list:
        return [adaptation.get_problem_type() for adaptation in report.get_adaptations()]

    def _check(self, model, report, attribute_owner: str = 'Car') -> None:
        objects = {obj.get_name(): obj for obj in model.get_objects()}
        self.assertNotIn('Vehicle', objects)
        self.assertEqual(objects[attribute_owner].get_parents(), [])
        self.assertEqual([a.get_name() for a in model.get_associations()], [])
        kinds = self._kinds(report)
        self.assertIn('Interface skipped', kinds)
        self.assertIn('Interface relationship skipped', kinds)
        self.assertNotIn('Unresolved generalization', kinds)
        self.assertNotIn('Unresolved reference', kinds)

    def test_plantuml(self) -> None:
        model, report = self._import(PlantUmlImporter(), 'interfaces.txt', '@startuml\n'
                                     'interface Vehicle {\n  speed : int\n  drive()\n}\n'
                                     'class Car {\n  name : String\n}\n'
                                     'Car ..|> Vehicle\nCar ..|> Undeclared\nVehicle <|-- Car\n'
                                     'Garage --> Vehicle\n@enduml\n')
        self._check(model, report)
        objects = {obj.get_name(): obj for obj in model.get_objects()}
        self.assertNotIn('Undeclared', objects)
        self.assertEqual([a.get_name() for a in objects['Car'].get_regular_attributes()], ['name'])
        self.assertFalse(model.get_is_adapted())

    def test_plantuml_attribute_typed_by_interface(self) -> None:
        model, report = self._import(PlantUmlImporter(), 'typed.txt', '@startuml\n'
                                     'interface Vehicle\nclass Garage {\n  vehicle : Vehicle\n}\n@enduml\n')
        attribute = model.get_objects()[0].get_regular_attributes()[0]
        self.assertEqual(attribute.get_attr_type(), 'String')
        self.assertIn('Interface type', self._kinds(report))
        self.assertNotIn('Unknown type', self._kinds(report))
        self.assertTrue(model.get_is_adapted())

    def test_ecore(self) -> None:
        model, report = self._import(EcoreImporter(), 'interfaces.ecore', ECORE_HEAD +
                                     '<eClassifiers xsi:type="ecore:EClass" name="Vehicle" interface="true">'
                                     '<eStructuralFeatures xsi:type="ecore:EAttribute" name="speed" '
                                     'eType="ecore:EDataType http://www.eclipse.org/emf/2002/Ecore#//EInt"/>'
                                     '</eClassifiers>'
                                     '<eClassifiers xsi:type="ecore:EClass" name="Car" eSuperTypes="#//Vehicle">'
                                     '<eStructuralFeatures xsi:type="ecore:EReference" name="towed" eType="#//Vehicle"/>'
                                     '</eClassifiers>'
                                     '<eClassifiers xsi:type="ecore:EClass" name="Garage">'
                                     '<eStructuralFeatures xsi:type="ecore:EAttribute" name="vehicle" eType="#//Vehicle"/>'
                                     '</eClassifiers>' + ECORE_TAIL)
        self._check(model, report)
        garage = {obj.get_name(): obj for obj in model.get_objects()}['Garage']
        self.assertEqual(garage.get_regular_attributes()[0].get_attr_type(), 'String')
        self.assertIn('Interface type', self._kinds(report))
        self.assertTrue(model.get_is_adapted())

    def test_xmi(self) -> None:
        model, report = self._import(XmiImporter(), 'interfaces.xmi', XMI_HEAD +
                                     '<packagedElement xsi:type="uml:Interface" xmi:id="v" name="Vehicle"/>'
                                     '<packagedElement xsi:type="uml:Class" xmi:id="c" name="Car">'
                                     '<generalization xmi:id="g" general="v"/>'
                                     '<interfaceRealization xmi:id="r" supplier="v" client="c" contract="v"/>'
                                     f'<ownedAttribute xmi:id="n" name="name">{STRING}</ownedAttribute>'
                                     '</packagedElement>'
                                     '<packagedElement xsi:type="uml:Association" xmi:id="as" name="parks" '
                                     'memberEnd="e1 e2">'
                                     '<ownedEnd xmi:id="e1" name="car" type="c" association="as"/>'
                                     '<ownedEnd xmi:id="e2" name="vehicle" type="v" association="as"/>'
                                     '</packagedElement>' + XMI_TAIL)
        self._check(model, report)
        self.assertFalse(model.get_is_adapted())

    def test_xmi_attribute_typed_by_interface(self) -> None:
        model, report = self._import(XmiImporter(), 'typed.xmi', XMI_HEAD +
                                     '<packagedElement xsi:type="uml:Interface" xmi:id="v" name="Vehicle"/>'
                                     '<packagedElement xsi:type="uml:Class" xmi:id="g" name="Garage">'
                                     '<ownedAttribute xmi:id="a" name="vehicle" type="v"/></packagedElement>' + XMI_TAIL)
        self.assertEqual(model.get_objects()[0].get_regular_attributes()[0].get_attr_type(), 'String')
        self.assertIn('Interface type', self._kinds(report))
        self.assertTrue(model.get_is_adapted())

    def test_severity(self) -> None:
        for kind, serious in [('Interface skipped', False), ('Interface relationship skipped', False),
                              ('Interface type', True)]:
            with self.subTest(kind=kind):
                self.assertEqual(ImportReport.is_serious_adaptation(ImportAdaptation(kind, '', kind)), serious)


if __name__ == '__main__':
    unittest.main()
