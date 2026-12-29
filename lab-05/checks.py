import collectors as gc


def check_mark():
    a, b, c, d = (gc.Object(name) for name in "ABCD")
    a.children = [b, None, b]
    b.children = [a]
    c.children = [d]
    d.children = [c]
    gc.heap.extend([a, b, c, d])
    gc.roots.append(a)
    assert gc.collect() == 2 and set(gc.heap) == {a, b}
    assert all(c is None or c in gc.heap for o in gc.heap for c in o.children)
    assert all(not o.marked for o in gc.heap)
    gc.roots.clear()
    assert gc.collect() == 2 and not gc.heap
    print("Mark-and-Sweep: A B -> empty")


def check_copy():
    model = gc.CopyingGC(3)
    a, b, _ = [model.allocate(c) for c in "ABC"]
    a.children = [b, b, None]
    b.children = [a]
    model.roots.extend([a, b])
    assert model.collect() == 1
    x, y = model.roots
    assert x is not a and y is not b
    assert x.children == [y, y, None] and y.children == [x]
    assert set(model.active) == {x, y}
    model.roots.append(model.allocate("D"))
    try:
        model.allocate("overflow")
    except MemoryError as error:
        print("Cheney: cycle and shared edge preserved;", error)
    else:
        raise AssertionError("expected allocation failure")


def check_generations():
    model = gc.GenerationalGC(4, 2)
    model.roots.append(model.allocate("A"))
    model.collect()
    b = model.allocate("B")
    model.write(model.roots[0], 0, b)
    model.collect()
    a = model.roots[0]
    assert a in model.old and model.remembered == {a}
    assert a.children[0] is not b
    model.collect()
    assert a.children[0] in model.old and not model.remembered
    model.write(a, 0, model.allocate("C"))
    assert model.remembered == {a}
    for _ in range(60):
        model.allocate("temporary")
    assert a.children[0].name == "C" and model.old == {a, a.children[0]}
    assert not model.remembered
    young = model.allocate("young")
    model.write(young, 0, a)
    model.write(a, 1, young)
    model.roots.clear()
    assert model.major() == 0 and model.remembered == {a}
    model.write(young, 0, None)
    assert model.major() == 2 and not model.old and not model.remembered
    print("Generational: promotion, barriers, minor and major GC passed")


if __name__ == "__main__":
    check_mark()
    check_copy()
    check_generations()
