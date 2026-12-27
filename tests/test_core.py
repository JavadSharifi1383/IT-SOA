import pytest

from mini_synapse.engine import Throttle
from mini_synapse.formats import build, format_from_content_type, render
from mini_synapse.mediators import EnrichMediator, FilterMediator, TransformMediator, build_sequence
from mini_synapse.message import Fault, Message


def test_json_and_xml_round_trip():
    assert build(render({"a": 1}, "json"), "json") == {"a": 1}
    assert build(render({"sku": "A & B"}, "xml"), "xml") == {"sku": "A & B"}


@pytest.mark.parametrize("body,fmt", [(b"{", "json"), (b"[1]", "json"), (b"<a>", "xml"), (b"<!DOCTYPE a><a/>", "xml")])
def test_bad_payload_is_a_400(body, fmt):
    with pytest.raises(Fault) as error:
        build(body, fmt)
    assert error.value.status == 400


def test_unknown_content_type():
    with pytest.raises(Fault) as error:
        format_from_content_type("text/plain")
    assert error.value.status == 415


def test_filter_stops_the_flow():
    FilterMediator("action", ["get"]).mediate(Message({"action": "get"}))
    for payload in ({}, {"action": "drop"}):
        with pytest.raises(Fault):
            FilterMediator("action", ["get"]).mediate(Message(payload))


def test_transform_renames_and_casts():
    msg = Message({"qty": "7", "ok": "false"})
    TransformMediator({"qty": "available"}, {"available": "int", "ok": "bool"}).mediate(msg)
    assert msg.payload == {"available": 7, "ok": False}


def test_enrich_adds_fixed_fields():
    msg = Message({"sku": "A"})
    EnrichMediator({"source": "bus", "channel": "api"}).mediate(msg)
    assert msg.payload == {"sku": "A", "source": "bus", "channel": "api"}


def test_unknown_mediator_is_rejected():
    with pytest.raises(ValueError):
        build_sequence([{"teleport": {}}])


def test_throttle_window():
    now = [0.0]
    throttle = Throttle(2, window=60, clock=lambda: now[0])
    throttle.check()
    throttle.check()
    with pytest.raises(Fault) as error:
        throttle.check()
    assert error.value.status == 429
    now[0] = 60
    throttle.check()
