"""
gap_tree.py - Red-black tree of non-overlapping bookings, augmented with
minStart / maxEnd / maxGap so that "find the earliest free slot of length d"
runs in O(log n).

Course: CIE3090 Computer Algorithms - Augmenting Data Structures.

Time unit: integer minutes. A booking occupies the half-open interval
[start, end).  `end` is the *effective* end, i.e. surgery end + turnover time,
so turnover (cleaning/set-up) is built into the occupied interval.

Augmented fields of node x (all functions of x and its children only):
    min_start(x) : start of the leftmost booking in the subtree of x
    max_end(x)   : end of the rightmost booking in the subtree of x
    max_gap(x)   : largest idle gap between two CONSECUTIVE bookings that are
                   both inside the subtree of x (0 if fewer than two bookings)
"""
import bisect

RED, BLACK = 0, 1


class Node:
    __slots__ = ("start", "end", "label", "color", "left", "right", "parent",
                 "min_start", "max_end", "max_gap")

    def __init__(self, start, end, label=None):
        self.start = start
        self.end = end
        self.label = label
        self.color = RED
        self.left = self.right = self.parent = None
        self.min_start = start
        self.max_end = end
        self.max_gap = 0


class GapTree:
    """Schedule of one resource (e.g. one operating room) for the window
    [day_start, day_end].  Two 1-minute sentinel bookings, one just before
    day_start and one starting at day_end, turn the two edge gaps into
    ordinary internal gaps, so no special cases are needed."""

    def __init__(self, day_start, day_end):
        self.day_start, self.day_end = day_start, day_end
        nil = Node(0, 0)
        nil.color = BLACK
        nil.left = nil.right = nil.parent = nil
        nil.max_gap = 0
        self.NIL = nil
        self.root = nil
        self.size = 0
        self.visits = 0          # nodes examined by the last/accumulated queries
        self._insert_raw(Node(day_start - 1, day_start, "<open>"))
        self._insert_raw(Node(day_end, day_end + 1, "<close>"))

    # ------------------------------------------------------------------ fields
    def _recompute(self, x):
        nil = self.NIL
        l, r = x.left, x.right
        if l is nil:
            x.min_start = x.start
            g = 0
        else:
            x.min_start = l.min_start
            g = max(l.max_gap, x.start - l.max_end)
        if r is nil:
            x.max_end = x.end
        else:
            x.max_end = r.max_end
            g = max(g, r.max_gap, r.min_start - x.end)
        x.max_gap = g

    def _recompute_up(self, x):
        nil = self.NIL
        while x is not nil:
            self._recompute(x)
            x = x.parent

    # --------------------------------------------------------------- rotations
    def _left_rotate(self, x):
        nil = self.NIL
        y = x.right
        x.right = y.left
        if y.left is not nil:
            y.left.parent = x
        y.parent = x.parent
        if x.parent is nil:
            self.root = y
        elif x is x.parent.left:
            x.parent.left = y
        else:
            x.parent.right = y
        y.left = x
        x.parent = y
        self._recompute(x)       # lower node first
        self._recompute(y)

    def _right_rotate(self, y):
        nil = self.NIL
        x = y.left
        y.left = x.right
        if x.right is not nil:
            x.right.parent = y
        x.parent = y.parent
        if y.parent is nil:
            self.root = x
        elif y is y.parent.left:
            y.parent.left = x
        else:
            y.parent.right = x
        x.right = y
        y.parent = x
        self._recompute(y)       # lower node first
        self._recompute(x)

    # ------------------------------------------------------------------ insert
    def _insert_raw(self, z):
        nil = self.NIL
        z.left = z.right = nil
        y, x = nil, self.root
        while x is not nil:
            y = x
            x = x.left if z.start < x.start else x.right
        z.parent = y
        if y is nil:
            self.root = z
        elif z.start < y.start:
            y.left = z
        else:
            y.right = z
        z.color = RED
        self._recompute(z)
        self._recompute_up(z.parent)         # fields on the search path
        self._insert_fixup(z)
        self.size += 1

    def _insert_fixup(self, z):
        while z.parent.color == RED:
            if z.parent is z.parent.parent.left:
                y = z.parent.parent.right
                if y.color == RED:
                    z.parent.color = BLACK
                    y.color = BLACK
                    z.parent.parent.color = RED
                    z = z.parent.parent
                else:
                    if z is z.parent.right:
                        z = z.parent
                        self._left_rotate(z)
                    z.parent.color = BLACK
                    z.parent.parent.color = RED
                    self._right_rotate(z.parent.parent)
            else:
                y = z.parent.parent.left
                if y.color == RED:
                    z.parent.color = BLACK
                    y.color = BLACK
                    z.parent.parent.color = RED
                    z = z.parent.parent
                else:
                    if z is z.parent.left:
                        z = z.parent
                        self._right_rotate(z)
                    z.parent.color = BLACK
                    z.parent.parent.color = RED
                    self._left_rotate(z.parent.parent)
        self.root.color = BLACK

    # ------------------------------------------------------------------ delete
    def _transplant(self, u, v):
        nil = self.NIL
        if u.parent is nil:
            self.root = v
        elif u is u.parent.left:
            u.parent.left = v
        else:
            u.parent.right = v
        v.parent = u.parent

    def _minimum(self, x):
        while x.left is not self.NIL:
            x = x.left
        return x

    def _delete_node(self, z):
        nil = self.NIL
        y, y_color = z, z.color
        if z.left is nil:
            x = z.right
            fix_start = z.parent
            self._transplant(z, z.right)
        elif z.right is nil:
            x = z.left
            fix_start = z.parent
            self._transplant(z, z.left)
        else:
            y = self._minimum(z.right)
            y_color = y.color
            x = y.right
            if y.parent is z:
                x.parent = y
                fix_start = y
            else:
                fix_start = y.parent
                self._transplant(y, y.right)
                y.right = z.right
                y.right.parent = y
            self._transplant(z, y)
            y.left = z.left
            y.left.parent = y
            y.color = z.color
        self._recompute_up(fix_start)         # fields on the affected path
        if y_color == BLACK:
            self._delete_fixup(x)
        self.size -= 1

    def _delete_fixup(self, x):
        while x is not self.root and x.color == BLACK:
            if x is x.parent.left:
                w = x.parent.right
                if w.color == RED:
                    w.color = BLACK
                    x.parent.color = RED
                    self._left_rotate(x.parent)
                    w = x.parent.right
                if w.left.color == BLACK and w.right.color == BLACK:
                    w.color = RED
                    x = x.parent
                else:
                    if w.right.color == BLACK:
                        w.left.color = BLACK
                        w.color = RED
                        self._right_rotate(w)
                        w = x.parent.right
                    w.color = x.parent.color
                    x.parent.color = BLACK
                    w.right.color = BLACK
                    self._left_rotate(x.parent)
                    x = self.root
            else:
                w = x.parent.left
                if w.color == RED:
                    w.color = BLACK
                    x.parent.color = RED
                    self._right_rotate(x.parent)
                    w = x.parent.left
                if w.right.color == BLACK and w.left.color == BLACK:
                    w.color = RED
                    x = x.parent
                else:
                    if w.left.color == BLACK:
                        w.right.color = BLACK
                        w.color = RED
                        self._left_rotate(w)
                        w = x.parent.left
                    w.color = x.parent.color
                    x.parent.color = BLACK
                    w.left.color = BLACK
                    self._right_rotate(x.parent)
                    x = self.root
        x.color = BLACK

    # ------------------------------------------------------------ navigation
    def _floor(self, t):
        """Booking with the largest start <= t (None if there is none)."""
        nil, x, best = self.NIL, self.root, None
        while x is not nil:
            if x.start <= t:
                best, x = x, x.right
            else:
                x = x.left
        return best

    def _successor(self, x):
        nil = self.NIL
        if x.right is not nil:
            return self._minimum(x.right)
        y = x.parent
        while y is not nil and x is y.right:
            x, y = y, y.parent
        return None if y is nil else y

    def _find(self, start):
        x = self.root
        while x is not self.NIL and x.start != start:
            x = x.left if start < x.start else x.right
        return None if x is self.NIL else x

    # --------------------------------------------------------- public API
    def book(self, start, end, label=None):
        """Insert a booking [start, end). Returns True, or False if it is
        outside the day window or overlaps an existing booking. O(log n)."""
        if not (self.day_start <= start < end <= self.day_end):
            return False
        p = self._floor(start)
        q = self._successor(p)
        if p.end > start or q.start < end:
            return False
        self._insert_raw(Node(start, end, label))
        return True

    def cancel(self, start):
        """Remove the booking that starts exactly at `start`. O(log n)."""
        z = self._find(start)
        if z is None or z.label in ("<open>", "<close>"):
            return False
        self._delete_node(z)
        return True

    def largest_gap(self):
        """Largest idle gap of the whole day. O(1)."""
        return self.root.max_gap

    def first_fit(self, d, t0=None):
        """Earliest start time s >= t0 such that [s, s+d) is free (d >= 1).
        Returns None if no such slot exists inside the day window. O(log n)."""
        if t0 is None or t0 < self.day_start:
            t0 = self.day_start
        p = self._floor(t0)
        f = max(t0, p.end)
        q = self._successor(p)
        if q is None:
            return None
        self.visits += 1
        if q.start - f >= d:
            return f
        return self._search(self.root, q.end, d)

    def _search(self, x, E, d):
        """Leftmost gap of length >= d whose start is >= E, inside subtree x."""
        if x is self.NIL or x.max_end <= E or x.max_gap < d:
            return None
        self.visits += 1
        r = self._search(x.left, E, d)
        if r is not None:
            return r
        if x.left is not self.NIL:
            gs = x.left.max_end
            if gs >= E and x.start - gs >= d:
                return gs
        if x.right is not self.NIL:
            gs = x.end
            if gs >= E and x.right.min_start - gs >= d:
                return gs
        return self._search(x.right, E, d)

    # ------------------------------------------------------------ utilities
    def bookings(self):
        """In-order list of (start, end, label), sentinels excluded."""
        out, stack, x = [], [], self.root
        while stack or x is not self.NIL:
            while x is not self.NIL:
                stack.append(x)
                x = x.left
            x = stack.pop()
            if x.label not in ("<open>", "<close>"):
                out.append((x.start, x.end, x.label))
            x = x.right
        return out

    def height(self, x=None):
        x = self.root if x is None else x
        if x is self.NIL:
            return 0
        return 1 + max(self.height(x.left), self.height(x.right))

    def check(self):
        """Verify BST order, red-black rules, parent links, non-overlap and
        that every augmented field equals its from-scratch value."""
        nil = self.NIL
        assert self.root.color == BLACK and nil.color == BLACK

        def rec(x, lo, hi):
            if x is nil:
                return 1, 0
            assert lo < x.start < hi or (lo is None), "BST order"
            if x.color == RED:
                assert x.left.color == BLACK and x.right.color == BLACK, "red-red"
            if x.left is not nil:
                assert x.left.parent is x
            if x.right is not nil:
                assert x.right.parent is x
            bl, nl = rec(x.left, lo, x.start)
            br, nr = rec(x.right, x.start, hi)
            assert bl == br, "black height"
            # fields from scratch
            items = []

            def inorder(n):
                if n is nil:
                    return
                inorder(n.left)
                items.append(n)
                inorder(n.right)
            inorder(x)
            for a, b in zip(items, items[1:]):
                assert a.end <= b.start, "overlap"
            gap = max([b.start - a.end for a, b in zip(items, items[1:])] or [0])
            assert x.min_start == items[0].start, "min_start"
            assert x.max_end == items[-1].end, "max_end"
            assert x.max_gap == gap, "max_gap"
            return bl + (1 if x.color == BLACK else 0), nl + nr + 1

        _, n = rec(self.root, float("-inf"), float("inf"))
        assert n == self.size
        return True


class SortedListSchedule:
    """Baseline: bookings in a Python list sorted by start; first-fit is a
    linear scan, insert/delete are O(n) list operations."""

    def __init__(self, day_start, day_end):
        self.day_start, self.day_end = day_start, day_end
        self.items = [(day_start - 1, day_start), (day_end, day_end + 1)]
        self.scanned = 0

    def book(self, start, end, label=None):
        if not (self.day_start <= start < end <= self.day_end):
            return False
        i = bisect.bisect_right(self.items, (start, float("inf"))) - 1
        if self.items[i][1] > start or self.items[i + 1][0] < end:
            return False
        self.items.insert(i + 1, (start, end))
        return True

    def cancel(self, start):
        i = bisect.bisect_left(self.items, (start, -float("inf")))
        if i < len(self.items) and self.items[i][0] == start and 0 < i < len(self.items) - 1:
            del self.items[i]
            return True
        return False

    def largest_gap(self):
        return max(b[0] - a[1] for a, b in zip(self.items, self.items[1:]))

    def first_fit(self, d, t0=None):
        f = self.day_start if t0 is None else max(t0, self.day_start)
        for s, e in self.items:
            self.scanned += 1
            if e <= f:
                continue
            if s - f >= d:
                return f
            f = max(f, e)
        return None

    def bookings(self):
        return list(self.items[1:-1])
