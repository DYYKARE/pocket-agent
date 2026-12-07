import pytest

from pocket_agent import config as cfg
from pocket_agent.config import AgentConfig


def test_save_and_load_roundtrip(config):
    path = cfg.save_config(config)
    assert path.name == "agent.yaml"
    assert cfg.load_config("test-agent") == config


def test_defaults_are_safe(config):
    assert config.permission == "read"
    assert config.tools is False


def test_list_agents(config):
    assert cfg.list_agents() == []
    cfg.save_config(config)
    assert cfg.list_agents() == ["test-agent"]


@pytest.mark.parametrize("name", ["", "has space", "../escape", "a/b", ".hidden", "x" * 51])
def test_invalid_names_are_rejected(name, docs):
    with pytest.raises(ValueError):
        AgentConfig(name=name, folder=str(docs), model="m").validate()


def test_no_delete_permission(docs):
    with pytest.raises(ValueError, match="delete"):
        AgentConfig(name="a", folder=str(docs), model="m", permission="delete").validate()


def test_unknown_keys_in_yaml_are_ignored(config):
    path = cfg.save_config(config)
    path.write_text(path.read_text() + "some_future_option: 42\n")
    assert cfg.load_config("test-agent").name == "test-agent"


def test_load_missing_agent():
    with pytest.raises(FileNotFoundError):
        cfg.load_config("nope")


def test_delete_agent_never_touches_user_files(config, docs):
    cfg.save_config(config)
    before = sorted(p.as_posix() for p in docs.rglob("*"))
    cfg.delete_agent("test-agent")
    assert cfg.list_agents() == []
    assert sorted(p.as_posix() for p in docs.rglob("*")) == before


def test_delete_refuses_bad_names():
    with pytest.raises(ValueError):
        cfg.delete_agent("../../something")


def test_every_template_has_a_label():
    from pocket_agent.config import TEMPLATE_LABELS, TEMPLATES

    assert set(TEMPLATES) | {"custom"} == set(TEMPLATE_LABELS)
    assert "diagnose" in TEMPLATES["clinic"]  # the clinic template must not play doctor
