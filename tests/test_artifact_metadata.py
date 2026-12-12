import json

from python_genshin_artifact import gen_artifact_meta_as_json


def test_artifact_set_metadata():
    artifacts = json.loads(gen_artifact_meta_as_json())
    names = {artifact["name"] for artifact in artifacts}
    assert {"LongNightsOath", "FinaleOfTheDeepGalleries"} <= names
