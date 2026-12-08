"""Integration checks for standard and Simple FMMLx export."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from xml.dom import minidom

from src.exporters.simple_fmmlx import export_simple_fmmlx
from src.exporters.simple_fmmlx_transformer import SimpleFmmlxTransformer
from src.gui.app import ModelDeepenerApp
from src.importers import CsvImporter


class SimpleExportTests(unittest.TestCase):
    def test_current_model_is_exported_and_transformed(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            source = folder / 'source.csv'
            source.write_text('name,age\nAlice,22\n', encoding='utf-8')
            model, _ = CsvImporter().import_file(str(source))
            standard = folder / 'standard.xml'
            expected = folder / 'expected.xml'
            actual = folder / 'simple.xml'
            model.export_xml(str(standard), project_name=model.path_name)
            SimpleFmmlxTransformer(str(standard)).write_simple_fmmlx(str(expected))
            export_simple_fmmlx(model, str(actual))
            self.assertEqual(minidom.parse(str(actual)).toxml(), minidom.parse(str(expected)).toxml())
            self.assertEqual(minidom.parse(str(standard)).documentElement.tagName, 'XModelerPackage')
            self.assertEqual(minidom.parse(str(actual)).documentElement.tagName, 'MultiLevelModel')

    def test_simple_export_checks_constraints_and_uses_options(self):
        model = Mock(path_name='Root::Example')
        model.validate_basemlm_integrity.return_value = []
        ui = SimpleNamespace(current_model=model, current_file_path='example.xml',
                             _show_information=Mock(), _show_warning=Mock(), _show_error=Mock(),
                             _ask_instances_per_class=Mock(return_value=(3, 'fmmlx')),
                             _ask_save_file=Mock(return_value='simple.xml'), _export_simple_xml_model=Mock())
        ui._run_model_task = lambda count, message, work, success, failure: success(work(None)) if message.startswith('Checking') else None
        ModelDeepenerApp._export_current_simple_model(ui)
        model.validate_basemlm_integrity.assert_called_once()
        ui._export_simple_xml_model.assert_called_once()

    def test_invalid_model_does_not_open_save_dialog(self):
        model = Mock()
        model.validate_basemlm_integrity.return_value = ['invalid']
        ui = SimpleNamespace(current_model=model, _show_warning=Mock(), _ask_save_file=Mock())
        ui._run_model_task = lambda count, message, work, success, failure: success(work(None))
        ModelDeepenerApp._export_current_simple_model(ui)
        ui._show_warning.assert_called_once()
        ui._ask_save_file.assert_not_called()

    def test_export_all_passes_chosen_format_to_model_selection(self):
        for selected in ("standard", "simple", None):
            ui = SimpleNamespace(loaded_models=[object()], _ask_fmmlx_export_format=Mock(return_value=selected),
                                 _select_models_for_batch=Mock())
            ModelDeepenerApp._export_all_models(ui)
            if selected:
                ui._select_models_for_batch.assert_called_once_with(inspect=False, export_format=selected)
            else:
                ui._select_models_for_batch.assert_not_called()

    def test_single_export_writes_both_formats(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder, "source.csv")
            source.write_text("name,age\nAlice,22\n", encoding="utf-8")
            model, _ = CsvImporter().import_file(str(source))
            for simple in (False, True):
                target = Path(folder, "simple.xml" if simple else "standard.xml")
                ui = SimpleNamespace(current_model=model, current_file_path=str(source),
                                     _ask_instances_per_class=Mock(return_value=(2, "both")),
                                     _ask_save_file=Mock(return_value=str(target)),
                                     _show_information=Mock(), _show_error=Mock())
                ui._run_model_task = lambda count, message, work, success, failure: success(work(None))
                method = ModelDeepenerApp._export_simple_xml_model if simple else ModelDeepenerApp._export_current_xml_model
                method(ui)
                self.assertEqual(minidom.parse(str(target)).documentElement.tagName,
                                 "MultiLevelModel" if simple else "XModelerPackage")
                ui._show_error.assert_not_called()

    def test_deepening_export_supports_both_formats(self):
        from src.model_deepening.model_deepening import ModelDeepening
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder, "source.csv")
            source.write_text("name\nAlice\n", encoding="utf-8")
            model, _ = CsvImporter().import_file(str(source))
            for export_format, tag in (("standard", "XModelerPackage"), ("simple", "MultiLevelModel")):
                target = Path(folder, export_format + ".xml")
                ModelDeepening(model).export_fmmlx_model_as_xml(export_format, str(target))
                self.assertEqual(minidom.parse(str(target)).documentElement.tagName, tag)

    def test_csv_model_exports_both_xml_formats(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder, "source.csv")
            source.write_text("name,age\nAlice,22\n", encoding="utf-8")
            model, _ = CsvImporter().import_file(str(source))
            for export_format, tag in (("XML", "XModelerPackage"), ("SIMPLE", "MultiLevelModel")):
                target = Path(folder, export_format + ".xml")
                ui = SimpleNamespace(current_file_path=str(source), current_selected_columns=["name", "age"],
                                     current_model=model, _ask_csv_export_options=Mock(return_value=(export_format, 2, "both")),
                                     _ask_save_file=Mock(return_value=str(target)), _display_file_type=lambda value: value,
                                     _show_information=Mock(), _show_error=Mock())
                ui._run_model_task = lambda count, message, work, success, failure: success(work(None))
                ModelDeepenerApp._export_current_csv_model(ui)
                self.assertEqual(minidom.parse(str(target)).documentElement.tagName, tag)
                ui._show_error.assert_not_called()

    def test_csv_model_can_export_simple_fmmlx(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder, "source.csv")
            source.write_text("name\nAlice\n", encoding="utf-8")
            model = Mock(path_name="Root::source")
            ui = SimpleNamespace(current_file_path=str(source), current_selected_columns=["name"],
                                 current_model=model, _ask_csv_export_options=Mock(return_value=("SIMPLE", 2, "both")),
                                 _ask_save_file=Mock(return_value=str(Path(folder, "source.xml"))),
                                 _display_file_type=lambda value: value, _show_information=Mock(), _show_error=Mock())
            ui._run_model_task = lambda count, message, work, success, failure: success(work(None))
            with patch("src.gui.app.export_simple_fmmlx") as export:
                ModelDeepenerApp._export_current_csv_model(ui)
            export.assert_called_once_with(model, str(Path(folder, "source.xml")), 2, "both")
            self.assertEqual(ui._ask_save_file.call_args.kwargs["default_extension"], ".xml")


if __name__ == '__main__':
    unittest.main()
