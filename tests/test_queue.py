"""DSA tests - custom Queue and ClinicQueue (run: python -m pytest -v)"""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from clinic_queue import ClinicQueue, Queue, QueueEmptyError  # noqa: E402


def ticket(i, level="Regular"):
    return {"visit_id": i, "ticket_no": f"T-{i}", "priority_level": level}


def test_fifo_order():
    q = Queue()
    for i in range(1, 4):
        q.enqueue(i)
    assert q.size() == 3
    assert [q.dequeue(), q.dequeue(), q.dequeue()] == [1, 2, 3]
    assert q.is_empty()


def test_dequeue_empty_raises():
    with pytest.raises(QueueEmptyError):
        Queue().dequeue()


def test_peek_does_not_remove():
    q = Queue()
    q.enqueue("a")
    assert q.peek() == "a"
    assert q.size() == 1


def test_remove_head_middle_tail():
    q = Queue()
    for i in range(1, 6):
        q.enqueue(i)
    assert q.remove(lambda x: x == 1) == 1   # head
    assert q.remove(lambda x: x == 3) == 3   # middle
    assert q.remove(lambda x: x == 5) == 5   # tail
    assert q.to_list() == [2, 4]
    q.enqueue(6)                              # tail pointer still correct
    assert q.to_list() == [2, 4, 6]
    assert q.remove(lambda x: x == 99) is None


def test_priority_lane_served_first():
    cq = ClinicQueue()
    cq.add(ticket(1, "Regular"))
    cq.add(ticket(2, "Senior"))
    cq.add(ticket(3, "Regular"))
    cq.add(ticket(4, "Urgent"))
    order = [cq.call_next()["visit_id"] for _ in range(4)]
    assert order == [2, 4, 1, 3]


def test_upcoming_matches_call_order():
    cq = ClinicQueue()
    for i, lvl in enumerate(["Regular", "PWD", "Regular", "Pregnant"], start=1):
        cq.add(ticket(i, lvl))
    assert [t["visit_id"] for t in cq.upcoming(4)] == [2, 4, 1, 3]
    assert cq.peek_next()["visit_id"] == 2


def test_cancel_from_either_lane():
    cq = ClinicQueue()
    cq.add(ticket(1, "Regular"))
    cq.add(ticket(2, "Senior"))
    assert cq.cancel(2)["visit_id"] == 2
    assert cq.cancel(1)["visit_id"] == 1
    assert cq.is_empty()


def test_position_counts_priority_lane_first():
    cq = ClinicQueue()
    cq.add(ticket(1, "Regular"))
    cq.add(ticket(2, "Senior"))
    assert cq.position(2) == 1
    assert cq.position(1) == 2
    assert cq.position(99) is None


def test_call_next_on_empty_clinic_queue():
    with pytest.raises(QueueEmptyError):
        ClinicQueue().call_next()
