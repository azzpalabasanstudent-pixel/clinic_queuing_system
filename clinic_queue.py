"""
clinic_queue.py  -  CORE DATA STRUCTURE (DSA Final Project)

Custom Queue (FIFO) built from scratch using a singly linked list,
plus a ClinicQueue that manages two lanes:
    * priority_lane : Senior, PWD, Pregnant, Urgent
    * regular_lane  : everyone else

Rule: call_next() always serves the priority lane first.
      Inside each lane, patients are served First-In, First-Out.

No Python list.pop(0), collections.deque, or queue module is used
for the core logic. Everything is done with our own Node links.
"""


class QueueEmptyError(Exception):
    """Raised when we try to dequeue/peek an empty queue."""


class Node:
    """One box in the linked list. Holds a ticket and a link to the next box."""

    def __init__(self, data):
        self.data = data      # the ticket (a dict)
        self.next = None      # link to the next Node


class Queue:
    """FIFO queue using a linked list with head (front) and tail (back) pointers.

    enqueue -> add at the tail   O(1)
    dequeue -> remove at the head O(1)
    """

    def __init__(self):
        self.head = None   # front of the line (served next)
        self.tail = None   # back of the line (newest)
        self._size = 0

    def enqueue(self, data):
        """Add a ticket to the back of the line. O(1)"""
        new_node = Node(data)
        if self.tail is None:          # empty queue
            self.head = new_node
            self.tail = new_node
        else:
            self.tail.next = new_node  # link old tail to new node
            self.tail = new_node       # move tail pointer
        self._size += 1

    def dequeue(self):
        """Remove and return the ticket at the front. O(1)"""
        if self.is_empty():
            raise QueueEmptyError("Queue is empty.")
        front = self.head
        self.head = front.next         # move head forward
        if self.head is None:          # queue became empty
            self.tail = None
        self._size -= 1
        return front.data

    def peek(self):
        """Look at the front ticket without removing it. O(1)"""
        if self.is_empty():
            raise QueueEmptyError("Queue is empty.")
        return self.head.data

    def is_empty(self):
        """O(1)"""
        return self.head is None

    def size(self):
        """O(1) - we keep a counter instead of counting nodes."""
        return self._size

    def remove(self, match):
        """Remove the first ticket where match(ticket) is True.
        Used when a ticket is cancelled. O(n) - we must walk the list.
        Returns the removed ticket, or None if not found.
        """
        previous = None
        current = self.head
        while current is not None:
            if match(current.data):
                if previous is None:           # removing the head
                    self.head = current.next
                else:
                    previous.next = current.next
                if current is self.tail:       # removing the tail
                    self.tail = previous
                self._size -= 1
                return current.data
            previous = current
            current = current.next
        return None

    def to_list(self, limit=None):
        """Traverse front -> back and return tickets (for display). O(n)"""
        items = []
        current = self.head
        while current is not None and (limit is None or len(items) < limit):
            items.append(current.data)
            current = current.next
        return items

    def clear(self):
        self.head = None
        self.tail = None
        self._size = 0


PRIORITY_TYPES = ("Senior", "PWD", "Pregnant", "Urgent")


class ClinicQueue:
    """Two-lane queue. Priority lane is always served before the regular lane."""

    def __init__(self):
        self.priority_lane = Queue()
        self.regular_lane = Queue()

    @staticmethod
    def is_priority(ticket):
        return ticket.get("priority_level") in PRIORITY_TYPES

    def add(self, ticket):
        """Put the ticket in the correct lane. O(1)"""
        if self.is_priority(ticket):
            self.priority_lane.enqueue(ticket)
        else:
            self.regular_lane.enqueue(ticket)

    def call_next(self):
        """Serve the next patient: priority lane first, then regular. O(1)
        Raises QueueEmptyError when nobody is waiting.
        """
        if not self.priority_lane.is_empty():
            return self.priority_lane.dequeue()
        if not self.regular_lane.is_empty():
            return self.regular_lane.dequeue()
        raise QueueEmptyError("No patients waiting.")

    def peek_next(self):
        """Who will be called next? (without removing) O(1). None if empty."""
        if not self.priority_lane.is_empty():
            return self.priority_lane.peek()
        if not self.regular_lane.is_empty():
            return self.regular_lane.peek()
        return None

    def cancel(self, visit_id):
        """Remove a ticket from whichever lane it is in. O(n)"""
        match = lambda t: t["visit_id"] == visit_id
        return self.priority_lane.remove(match) or self.regular_lane.remove(match)

    def take(self, visit_id):
        """Call ONE specific patient out of order (e.g. the next one is not around).
        Same linked-list removal as cancel(). O(n)"""
        return self.cancel(visit_id)

    def position(self, visit_id):
        """Place in line (1 = next to be called), or None if not waiting. O(n)
        Priority lane is counted first because it is served first."""
        place = 0
        for lane in (self.priority_lane, self.regular_lane):
            current = lane.head
            while current is not None:
                place += 1
                if current.data["visit_id"] == visit_id:
                    return place
                current = current.next
        return None

    def upcoming(self, limit=5):
        """Next tickets in the exact order they will be served. O(limit)"""
        tickets = self.priority_lane.to_list(limit)
        if len(tickets) < limit:
            tickets += self.regular_lane.to_list(limit - len(tickets))
        return tickets

    def waiting_count(self):
        return self.priority_lane.size() + self.regular_lane.size()

    def is_empty(self):
        return self.priority_lane.is_empty() and self.regular_lane.is_empty()

    def clear(self):
        self.priority_lane.clear()
        self.regular_lane.clear()
