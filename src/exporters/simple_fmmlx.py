"""Export an in-memory model using the Simple FMMLx Validator transformer."""
from pathlib import Path
from tempfile import TemporaryDirectory

from src.exporters.simple_fmmlx_transformer import SimpleFmmlxTransformer


def export_simple_fmmlx(model, target_path, max_instances_per_class=None, diagram_mode="both"):
    """Serialize the current model and transform the resulting standard FMMLx."""
    with TemporaryDirectory() as directory:
        standard_path = str(Path(directory) / "standard.xml")
        model.export_xml(standard_path, project_name=model.path_name,
                         max_instances_per_class=max_instances_per_class,
                         diagram_mode=diagram_mode)
        SimpleFmmlxTransformer(standard_path).write_simple_fmmlx(target_path)
