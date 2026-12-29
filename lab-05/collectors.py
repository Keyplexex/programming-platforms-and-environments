from dataclasses import dataclass, field


@dataclass(eq=False)
class Object:
    name: str
    children: list = field(default_factory=list)
    marked: bool = False
    forward: object = None
    age: int = 0


roots = []
heap = []


def trace(starts, allowed):
    pending = []
    for obj in starts:
        if obj in allowed and not obj.marked:
            obj.marked = True
            pending.append(obj)
    while pending:
        for child in pending.pop().children:
            if child in allowed and not child.marked:
                child.marked = True
                pending.append(child)


def mark():
    trace(roots, set(heap))


def sweep():
    before = len(heap)
    heap[:] = [obj for obj in heap if obj.marked]
    for obj in heap:
        obj.marked = False
    return before - len(heap)


def collect():
    mark()
    return sweep()


class Space:
    def __init__(self, capacity):
        self.slots = [None] * capacity
        self.free = 0

    def append(self, obj):
        if self.free == len(self.slots):
            raise MemoryError("semispace is full")
        self.slots[self.free] = obj
        self.free += 1
        return obj

    def __iter__(self):
        for i in range(self.free):
            yield self.slots[i]


class CopyingGC:
    def __init__(self, capacity):
        self.active = Space(capacity)
        self.spare = Space(capacity)
        self.roots = []

    def allocate(self, name):
        if self.active.free == len(self.active.slots):
            self.collect()
        return self.active.append(Object(name))

    def copy(self, obj):
        if obj is None:
            return None
        if obj.forward is None:
            obj.forward = self.spare.append(Object(obj.name, obj.children.copy()))
        return obj.forward

    def collect(self):
        for i, obj in enumerate(self.roots):
            self.roots[i] = self.copy(obj)
        scan = 0
        while scan < self.spare.free:
            obj = self.spare.slots[scan]
            obj.children = [self.copy(child) for child in obj.children]
            scan += 1
        previous = self.active.free
        self.active, self.spare = self.spare, self.active
        self.spare.free = 0
        return previous - self.active.free


class GenerationalGC(CopyingGC):
    def __init__(self, capacity, old_limit, threshold=2):
        super().__init__(capacity)
        self.old = set()
        self.old_limit = old_limit
        self.threshold = threshold
        self.remembered = set()

    def write(self, parent, index, child):
        if index == len(parent.children):
            parent.children.append(child)
        else:
            parent.children[index] = child
        if parent in self.old:
            self.remember(parent)

    def remember(self, obj):
        if any(c is not None and c not in self.old for c in obj.children):
            self.remembered.add(obj)
        else:
            self.remembered.discard(obj)

    def copy(self, obj):
        if obj is None or obj in self.old:
            return obj
        if obj.forward is None:
            moved = Object(obj.name, obj.children.copy(), age=obj.age + 1)
            if moved.age >= self.threshold:
                self.old.add(moved)
                self.promoted.append(moved)
            else:
                self.spare.append(moved)
            obj.forward = moved
        return obj.forward

    def update_children(self, obj):
        obj.children = [self.copy(child) for child in obj.children]
        if obj in self.old:
            self.remember(obj)

    def collect(self):
        previous = self.active.free
        self.promoted = []
        self.roots[:] = [self.copy(obj) for obj in self.roots]
        for obj in list(self.remembered):
            self.update_children(obj)
        scan = promoted_scan = 0
        while scan < self.spare.free or promoted_scan < len(self.promoted):
            if scan < self.spare.free:
                self.update_children(self.spare.slots[scan])
                scan += 1
            else:
                self.update_children(self.promoted[promoted_scan])
                promoted_scan += 1
        survivors = scan + promoted_scan
        self.promoted.clear()
        self.active, self.spare = self.spare, self.active
        self.spare.free = 0
        if len(self.old) > self.old_limit:
            self.major()
            if len(self.old) > self.old_limit:
                raise MemoryError("old generation is full")
        return previous - survivors

    def major(self):
        starts = self.roots.copy()
        for obj in self.active:
            starts.extend(obj.children)
        trace(starts, self.old)
        previous = len(self.old)
        self.old = {obj for obj in self.old if obj.marked}
        for obj in self.old:
            obj.marked = False
        self.remembered.intersection_update(self.old)
        return previous - len(self.old)
