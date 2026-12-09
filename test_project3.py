#!/usr/bin/env python3
# CS 4348 Project 3 - tests for project3.py
#
# usage: python3 test_project3.py
# It needs only project3.py next to it. Everything it creates goes in a temporary folder
# that is deleted at the end. It prints one line per failed check and a summary, and exits
# with code 1 if anything failed.

import hashlib
import os
import random
import shutil
import subprocess
import sys
import tempfile

import project3 as p

PROGRAM = os.path.join(os.path.dirname(os.path.abspath(__file__)), "project3.py")
passed = 0
failed = 0


# check() counts passes and failures instead of stopping at the first one. In the earlier
# projects I only found problems one at a time by reading output by eye, and this way one
# run lists everything that is wrong. The label says which check it was, so a failure
# line is enough to know where to look.
def check(condition, label):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print("FAIL: " + label)


# run() runs the real program as a separate process, the way a user would, and returns
# (exit code, stdout, stderr). The commands are tested through the command line and not by
# calling functions, because each run has to start with nothing in memory and find
# everything in the file, and because that is how the program will be graded.
def run(*args, cwd=None):
    result = subprocess.run([sys.executable, PROGRAM] + list(args), cwd=cwd,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            universal_newlines=True)
    return result.returncode, result.stdout, result.stderr


# md5() is how I check "the file must remain unmodified". Comparing a checksum before and
# after is stronger than checking that an error was printed.
def md5(path):
    with open(path, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


# Node counter. The spec says never more than 3 nodes in memory, and the best way to
# check that is to count them. I wrap Node.__init__ and add a __del__, so "alive" goes up
# when a node is created (a read or a new node) and down when Python frees it. "peak" is
# the highest value reached. This only changes the copy of the class inside this test
# program, not project3.py. Python frees an object the moment nothing refers to it, so
# the count is exact, and it is what showed me that the del lines in insert_pair matter.
alive = {"now": 0, "peak": 0}
_original_init = p.Node.__init__


def _counting_init(self, *args, **kwargs):
    _original_init(self, *args, **kwargs)
    alive["now"] += 1
    alive["peak"] = max(alive["peak"], alive["now"])


def _counting_del(self):
    alive["now"] -= 1


p.Node.__init__ = _counting_init
p.Node.__del__ = _counting_del


# validate_tree() walks the whole file and checks every rule of a B-tree, not just that
# the output looks right. It is allowed to hold many nodes because it is test code, so the
# node peak is always measured BEFORE it runs (it showed 4 on my first try, which was the
# checker and not the program). It checks: keys sorted and unique inside a node, every key
# inside the range its parent allows, all leaves at one depth, every node except the root
# holds 9 to 19 keys, unused slots are zero, child pointers match the key count, each
# parent field names the real parent, every block is reachable exactly once, and the file
# size matches the header. The last line compares the contents with what I inserted.
def validate_tree(path, expected, label):
    f, header = p.open_index(path)
    seen = set()
    contents = []
    leaf_depths = set()
    problems = []

    def walk(block_id, parent_id, low, high, depth):
        if block_id in seen or not 1 <= block_id < header.next_block_id:
            problems.append("bad or repeated block %d" % block_id)
            return
        seen.add(block_id)
        node = p.read_node(f, block_id)
        keys = node.keys[:node.num_keys]
        if node.parent_id != parent_id:
            problems.append("block %d has parent %d, expected %d" % (block_id, node.parent_id, parent_id))
        if keys != sorted(set(keys)):
            problems.append("block %d keys not sorted/unique" % block_id)
        if any((low is not None and k <= low) or (high is not None and k >= high) for k in keys):
            problems.append("block %d has a key outside its range" % block_id)
        if any(node.keys[i] or node.values[i] for i in range(node.num_keys, p.MAX_KEYS)):
            problems.append("block %d has leftover keys" % block_id)
        if block_id != header.root_id and node.num_keys < p.MIN_DEGREE - 1:
            problems.append("block %d is underfull (%d keys)" % (block_id, node.num_keys))
        if node.is_leaf():
            leaf_depths.add(depth)
            contents.extend(zip(keys, node.values[:node.num_keys]))
            if any(node.children):
                problems.append("leaf block %d has children" % block_id)
            return
        children = node.children[:node.num_keys + 1]
        if 0 in children or any(node.children[node.num_keys + 1:]):
            problems.append("block %d has wrong child pointers" % block_id)
            return
        for i, child in enumerate(children):
            walk(child, block_id, keys[i - 1] if i > 0 else low,
                 keys[i] if i < node.num_keys else high, depth + 1)
            if i < node.num_keys:
                contents.append((keys[i], node.values[i]))

    if header.root_id != 0:
        walk(header.root_id, 0, None, None, 1)
    f.close()
    if len(leaf_depths) > 1:
        problems.append("leaves at different depths %s" % sorted(leaf_depths))
    if seen != set(range(1, header.next_block_id)):
        problems.append("some blocks are not reachable")
    if os.path.getsize(path) != header.next_block_id * p.BLOCK_SIZE:
        problems.append("file size does not match the header")
    if contents != sorted(expected.items()):
        problems.append("contents differ from what was inserted")
    check(not problems, "%s: valid B-tree %s" % (label, problems[:3]))
    return max(leaf_depths) if leaf_depths else 0


# Basic commands, tested one process at a time. These are the rules in the spec that are
# easy to get wrong: create must refuse an existing file and leave it alone, a file that is
# not an index must be rejected by every command, numbers must be unsigned integers, and
# every mistake has to be an "Error:" line with exit code 1 and no traceback.
def test_basic_commands(tmp):
    index = os.path.join(tmp, "basic.idx")
    code, out, err = run("create", index)
    check(code == 0 and out == "" and err == "", "create works silently")
    with open(index, "rb") as f:
        data = f.read()
    check(len(data) == 512, "new index is exactly one block")
    check(data[:24] == b"4348PRJ3" + (0).to_bytes(8, "big") + (1).to_bytes(8, "big"),
          "header is magic, root 0, next block 1")
    check(data[24:] == bytes(488), "rest of the header block is zero")

    before = md5(index)
    code, out, err = run("create", index)
    check(code == 1 and err.startswith("Error:") and md5(index) == before,
          "create refuses an existing file and leaves it unchanged")

    check(run("search", index, "15")[0] == 1, "search in an empty tree is an error")
    for key, value in [(15, 100), (10, 50), (20, 200), (5, 1)]:
        code, out, err = run("insert", index, str(key), str(value))
        check(code == 0 and out == "" and err == "", "insert %d" % key)
    for key, value in [(5, 1), (10, 50), (15, 100), (20, 200)]:
        code, out, err = run("search", index, str(key))
        check(code == 0 and out == "%d,%d\n" % (key, value), "search finds %d" % key)
    code, out, err = run("search", index, "7")
    check(code == 1 and out == "" and err.startswith("Error:"), "search for a missing key is an error")

    before = md5(index)
    code, out, err = run("insert", index, "15", "999")
    check(code == 1 and md5(index) == before, "duplicate insert is refused and changes nothing")
    check(run("search", index, "15")[1] == "15,100\n", "duplicate did not overwrite the value")

    biggest = str(2 ** 64 - 1)
    check(run("insert", index, biggest, biggest)[0] == 0 and
          run("search", index, biggest)[1] == "%s,%s\n" % (biggest, biggest),
          "largest 8-byte key and value")

    before = md5(index)
    bad_numbers = ["abc", "-5", "1.5", "", " 7", "1_000", "0x10", str(2 ** 64)]
    for bad in bad_numbers:
        check(run("insert", index, bad, "1")[0] == 1, "insert rejects key %r" % bad)
        check(run("insert", index, "1", bad)[0] == 1, "insert rejects value %r" % bad)
        check(run("search", index, bad)[0] == 1, "search rejects key %r" % bad)
    check(md5(index) == before, "bad numbers changed nothing")

    wrong_counts = [("create",), ("create", "a", "b"), ("insert", index), ("insert", index, "1"),
                    ("insert", index, "1", "2", "3"), ("search", index), ("search",),
                    ("load", index), ("load",), ("print",), ("print", index, "x"),
                    ("extract", index), ("extract",), ("frobnicate", index), ("CREATE", "x.idx"), ()]
    for args in wrong_counts:
        code, out, err = run(*args)
        check(code == 1 and err.startswith("Error:") and "Traceback" not in err,
              "bad usage %s is a clean error" % (args,))

    junk = os.path.join(tmp, "junk.idx")
    with open(junk, "w") as f:
        f.write("this is not an index file\n")
    empty = os.path.join(tmp, "empty.idx")
    open(empty, "w").close()
    csv = os.path.join(tmp, "one.csv")
    with open(csv, "w") as f:
        f.write("1,1\n")
    for bad_index in [junk, empty, os.path.join(tmp, "missing.idx"), tmp]:
        for args in [("insert", "1", "1"), ("search", "1"), ("print",), ("load", csv),
                     ("extract", os.path.join(tmp, "never.csv"))]:
            code, out, err = run(args[0], bad_index, *args[1:])
            check(code == 1 and err.startswith("Error:") and "Traceback" not in err,
                  "%s on %s is a clean error" % (args[0], os.path.basename(bad_index)))
    check(not os.path.exists(os.path.join(tmp, "never.csv")), "extract from a bad index made no output file")
    with open(junk) as f:
        check(f.read() == "this is not an index file\n", "junk file was not modified")


# The first split, checked against exact block contents. With keys 1 to 19 the root is
# full. Inserting 20 must split the root before the insert: key 10 (the middle) goes up
# into a new root, keys 1-9 stay in block 1, keys 11-19 move to the new block 3, and then
# key 20 lands in block 3. The new root is block 2, because it is created before the
# sibling. This is the one test that pins down the exact layout, so it would catch an
# off-by-one in the median or in the parent and child pointers.
def test_first_split(tmp):
    index = os.path.join(tmp, "split.idx")
    run("create", index)
    for k in range(1, 20):
        run("insert", index, str(k), str(k * 10))
    check(os.path.getsize(index) == 1024, "19 keys fit in one node")
    run("insert", index, "20", "200")
    check(os.path.getsize(index) == 4 * 512, "20th key adds two blocks (new root, new sibling)")
    f, header = p.open_index(index)
    check((header.root_id, header.next_block_id) == (2, 4), "header after the split: root 2, next 4")
    left, root, right = p.read_node(f, 1), p.read_node(f, 2), p.read_node(f, 3)
    f.close()
    check(left.keys[:left.num_keys] == list(range(1, 10)) and left.parent_id == 2, "left half is keys 1-9")
    check(root.keys[:root.num_keys] == [10] and root.values[0] == 100 and root.parent_id == 0,
          "new root holds only key 10 and has parent 0")
    check(root.children[:2] == [1, 3] and not any(root.children[2:]), "root children are blocks 1 and 3")
    check(right.keys[:right.num_keys] == list(range(11, 21)) and right.parent_id == 2,
          "right half is keys 11-20")
    for k in (1, 9, 10, 11, 20):
        check(run("search", index, str(k))[1] == "%d,%d\n" % (k, k * 10), "search %d after the split" % k)


# Bigger trees are built inside this process, because thousands of separate processes
# would be slow, and then checked in four ways: the tree is valid, the keys come back in
# sorted order from walk_pairs, search finds every key that was put in, and the peak
# number of nodes alive at once was 3 or less. I use ascending, descending and random
# orders, because ascending order splits only the right edge of the tree, descending only
# the left edge, and random order splits everywhere, so together they exercise every path
# through split_child (root split, leaf split, internal split, and the parent updates).
# The random orders use a fixed seed so a failure can be repeated. One set uses huge keys
# to make sure big numbers survive the 8-byte encoding.
def test_big_trees(tmp):
    random.seed(4348)
    ascending = list(range(1, 3001))
    descending = list(range(3000, 0, -1))
    shuffled = list(range(1, 3001))
    random.shuffle(shuffled)
    huge = random.sample(range(0, 2 ** 64, 2 ** 50), 2000)
    cases = [("ascending", ascending), ("descending", descending), ("random", shuffled),
             ("random again", random.sample(range(1, 10 ** 9), 3000)), ("huge keys", huge)]
    for name, order in cases:
        path = os.path.join(tmp, "big.idx")
        if os.path.exists(path):
            os.remove(path)
        run("create", path)
        f, header = p.open_index(path)
        expected = {}
        alive["peak"] = 0
        for key in order:
            value = (key * 3 + 1) % 2 ** 64
            if not p.insert_pair(f, header, key, value):
                check(False, "%s: insert %d was refused" % (name, key))
            expected[key] = value
        insert_peak = alive["peak"]
        alive["peak"] = 0
        walked = list(p.walk_pairs(f, header.root_id))
        walk_peak = alive["peak"]
        alive["peak"] = 0
        wrong = [k for k in random.sample(order, 300) if p.search(f, header.root_id, k) != expected[k]]
        search_peak = alive["peak"]
        refused = [k for k in random.sample(order, 50) if p.insert_pair(f, header, k, 0)]
        f.close()
        check(insert_peak <= 3, "%s: at most 3 nodes during insert (saw %d)" % (name, insert_peak))
        check(walk_peak <= 3, "%s: at most 3 nodes during print (saw %d)" % (name, walk_peak))
        check(search_peak <= 3, "%s: at most 3 nodes during search (saw %d)" % (name, search_peak))
        check(walked == sorted(expected.items()), "%s: walk_pairs gives sorted pairs" % name)
        check(not wrong, "%s: search finds every key" % name)
        check(not refused, "%s: duplicates are refused" % name)
        height = validate_tree(path, expected, name)
        print("  %-13s %5d keys, height %d, peak nodes in memory: insert %d, print %d"
              % (name, len(order), height, insert_peak, walk_peak))


# load, print and extract, tested together because they should agree with each other. The
# csv has the awkward cases a user might send: a blank line, spaces around a pair, a
# Windows line ending and unsorted keys. The checks are: print is sorted, extract matches
# print, extract refuses to overwrite (checksum unchanged), loading the extracted file into
# a new index and extracting again gives an identical file (a round trip), a bad csv is
# refused as a whole and the index checksum does not change (even when the bad line is the
# last one), and a duplicate line is skipped while the others still go in.
def test_load_print_extract(tmp):
    index = os.path.join(tmp, "lpe.idx")
    csv = os.path.join(tmp, "input.csv")
    with open(csv, "w", newline="") as f:
        f.write("15,100\n\n 10 , 50 \r\n20,200\n5,1\n")
    run("create", index)
    code, out, err = run("print", index)
    check(code == 0 and out == "", "print on an empty index prints nothing")
    code, out, err = run("load", index, csv)
    check(code == 0 and out == "" and err == "", "load accepts blank lines, spaces and CRLF")
    code, out, err = run("print", index)
    check(out == "5,1\n10,50\n15,100\n20,200\n", "print is sorted key,value lines")

    out1 = os.path.join(tmp, "out1.csv")
    check(run("extract", index, out1)[0] == 0, "extract works")
    with open(out1) as f:
        check(f.read() == out, "extract writes the same lines as print")
    before = md5(out1)
    code, o, err = run("extract", index, out1)
    check(code == 1 and err.startswith("Error:") and md5(out1) == before,
          "extract refuses an existing file and leaves it unchanged")

    other = os.path.join(tmp, "other.idx")
    run("create", other)
    run("load", other, out1)
    out2 = os.path.join(tmp, "out2.csv")
    run("extract", other, out2)
    check(md5(out1) == md5(out2), "extract, load, extract gives an identical file")

    before = md5(index)
    bad_files = {"letter key": "1,1\n2,2\nx,3\n4,4\n", "one field": "1,1\n2\n",
                 "three fields": "1,2,3\n", "negative": "1,-5\n", "too big": "1,%d\n" % 2 ** 64,
                 "last line bad": "100,1\n101,2\n102,\n", "invalid bytes": None}
    for name, text in bad_files.items():
        path = os.path.join(tmp, "bad.csv")
        with open(path, "wb") as f:
            f.write(b"\xff\xfe\n" if text is None else text.encode())
        code, o, err = run("load", index, path)
        check(code == 1 and err.startswith("Error:") and "Traceback" not in err, "load rejects csv: " + name)
        check(md5(index) == before, "index unchanged after bad csv: " + name)
    check(run("load", index, os.path.join(tmp, "no.csv"))[0] == 1, "load rejects a missing csv")
    check(run("load", index, tmp)[0] == 1, "load rejects a folder as csv")

    dup = os.path.join(tmp, "dup.csv")
    with open(dup, "w") as f:
        f.write("10,999\n30,300\n30,301\n")
    code, o, err = run("load", index, dup)
    check(code == 0 and err.count("Warning") == 2, "load warns about each duplicate and still succeeds")
    check(run("print", index)[1] == "5,1\n10,50\n15,100\n20,200\n30,300\n",
          "duplicates skipped, new key inserted once, old value kept")

    check(run("extract", index, os.path.join(tmp, "no_such_dir", "x.csv"))[0] == 1,
          "extract into a missing folder is a clean error")
    check(run("create", os.path.join(tmp, "no_such_dir", "x.idx"))[0] == 1,
          "create in a missing folder is a clean error")


# A load of 3000 random pairs through the real command line, compared with the plain
# shell-style answer: the csv sorted by key. This is the check I would have used by eye on
# a small input, done for a size where the tree has three levels, so it also checks that
# load, split, print and extract work together across separate runs of the program.
def test_big_load(tmp):
    random.seed(7)
    keys = random.sample(range(1, 10 ** 9), 3000)
    csv = os.path.join(tmp, "big.csv")
    with open(csv, "w") as f:
        for k in keys:
            f.write("%d,%d\n" % (k, k % 977))
    index = os.path.join(tmp, "bigload.idx")
    run("create", index)
    check(run("load", index, csv)[0] == 0, "load of 3000 pairs")
    expected = "".join("%d,%d\n" % (k, k % 977) for k in sorted(keys))
    check(run("print", index)[1] == expected, "print equals the csv sorted by key")
    out = os.path.join(tmp, "bigout.csv")
    run("extract", index, out)
    with open(out) as f:
        check(f.read() == expected, "extract equals the csv sorted by key")
    for k in random.sample(keys, 20):
        check(run("search", index, str(k))[1] == "%d,%d\n" % (k, k % 977), "search %d after big load" % k)
    validate_tree(index, {k: k % 977 for k in keys}, "big load")


# main() runs every group in its own temporary folder and deletes it afterwards, so the
# tests never leave files behind and never touch any index I am working with.
def main():
    tmp = tempfile.mkdtemp(prefix="project3_test_")
    try:
        for test in [test_basic_commands, test_first_split, test_big_trees,
                     test_load_print_extract, test_big_load]:
            print(test.__name__)
            test(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("%d checks passed, %d failed" % (passed, failed))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()