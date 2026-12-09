#!/usr/bin/env python3
# CS 4348 Project 3 - B-tree index file manager
#
# usage: project3.py <command> [arguments]
#   create  <index file>               make a new, empty index file
#   insert  <index file> <key> <value> add one pair
#   search  <index file> <key>         print key,value, or an error if it is not there
#   load    <index file> <csv file>    insert every "key,value" line of a csv file
#   print   <index file>               print every pair, in key order
#   extract <index file> <csv file>    write every pair to a new csv file
#
# The index is a B-tree (minimal degree 10) stored in 512-byte blocks. It is read and
# written one node at a time and never has more than 3 nodes in memory.

import os
import sys

BLOCK_SIZE = 512
MAGIC = b"4348PRJ3"
MIN_DEGREE = 10

# 19 key/value pairs per node
MAX_KEYS = 2 * MIN_DEGREE - 1

# 20 child pointers per node
MAX_CHILDREN = 2 * MIN_DEGREE


# ---------- 8-byte big-endian helpers ----------

def to_bytes(n):
    return n.to_bytes(8, "big")


def from_bytes(b):
    return int.from_bytes(b, "big")


def error(msg):
    print("Error: " + msg, file=sys.stderr)
    sys.exit(1)


# ---------- header (block 0) ----------

class Header:
    def __init__(self, root_id=0, next_block_id=1):

        # 0 means the tree is empty
        self.root_id = root_id

        # where the next new node goes
        self.next_block_id = next_block_id

    def pack(self):
        data = MAGIC + to_bytes(self.root_id) + to_bytes(self.next_block_id)
        return data.ljust(BLOCK_SIZE, b"\x00")

    @staticmethod
    def unpack(data):
        if len(data) != BLOCK_SIZE or data[0:8] != MAGIC:
            return None
        return Header(from_bytes(data[8:16]), from_bytes(data[16:24]))


# ---------- node (one per block) ----------

class Node:
    def __init__(self, block_id, parent_id=0):
        self.block_id = block_id

        # 0 means this node is the root
        self.parent_id = parent_id
        self.num_keys = 0
        self.keys = [0] * MAX_KEYS
        self.values = [0] * MAX_KEYS

        # 0 means no child
        self.children = [0] * MAX_CHILDREN

    def is_leaf(self):
        # block 0 is the header, so a real child is never block 0
        return self.children[0] == 0

    def pack(self):
        data = to_bytes(self.block_id) + to_bytes(self.parent_id) + to_bytes(self.num_keys)
        data += b"".join(to_bytes(k) for k in self.keys)
        data += b"".join(to_bytes(v) for v in self.values)
        data += b"".join(to_bytes(c) for c in self.children)
        return data.ljust(BLOCK_SIZE, b"\x00")

    @staticmethod
    def unpack(data):
        node = Node(from_bytes(data[0:8]), from_bytes(data[8:16]))
        node.num_keys = from_bytes(data[16:24])
        pos = 24
        for i in range(MAX_KEYS):
            node.keys[i] = from_bytes(data[pos:pos + 8])
            pos += 8
        for i in range(MAX_KEYS):
            node.values[i] = from_bytes(data[pos:pos + 8])
            pos += 8
        for i in range(MAX_CHILDREN):
            node.children[i] = from_bytes(data[pos:pos + 8])
            pos += 8
        return node


# ---------- block I/O ----------

def read_block(f, block_id):
    f.seek(block_id * BLOCK_SIZE)
    data = f.read(BLOCK_SIZE)
    if len(data) != BLOCK_SIZE:
        error("block %d is missing or incomplete" % block_id)
    return data


def write_block(f, block_id, data):
    f.seek(block_id * BLOCK_SIZE)
    f.write(data)


def write_header(f, header):
    write_block(f, 0, header.pack())


def read_node(f, block_id):
    node = Node.unpack(read_block(f, block_id))
    if node.block_id != block_id or node.num_keys > MAX_KEYS:
        error("block %d is not a valid node" % block_id)
    return node


def write_node(f, node):
    write_block(f, node.block_id, node.pack())


def open_index(path):
    # opens an existing index file for reading and writing, returns (file, header)
    if not os.path.isfile(path):
        error("index file '%s' does not exist" % path)
    f = open(path, "r+b")
    header = Header.unpack(f.read(BLOCK_SIZE))
    if header is None or os.path.getsize(path) != header.next_block_id * BLOCK_SIZE:
        f.close()
        error("'%s' is not a valid index file" % path)
    return f, header


# ---------- argument checking ----------

def parse_uint(text, what):
    # the spec wants unsigned integers, so only plain digits that fit in 8 bytes.
    # I check the characters myself because int() also accepts "-5", " 7" and "1_000", and
    # str.isdigit() accepts digits from other scripts.
    if text == "" or any(c not in "0123456789" for c in text) or int(text) >= 2 ** 64:
        error("%s '%s' is not an unsigned integer" % (what, text))
    return int(text)


# ---------- search ----------

def search(f, root_id, key):
    # walks from the root down, keeping only the current node in memory.
    # returns the value for key, or None if the key is not in the tree
    block_id = root_id
    while block_id != 0:
        node = read_node(f, block_id)
        i = 0
        while i < node.num_keys and key > node.keys[i]:
            i += 1
        if i < node.num_keys and node.keys[i] == key:
            return node.values[i]

        # 0 for a leaf, which ends the loop
        block_id = node.children[i]
    return None


# ---------- insert ----------

def insert_in_leaf(node, key, value):
    # puts key/value into a leaf that is not full, keeping the keys sorted
    i = node.num_keys - 1
    while i >= 0 and node.keys[i] > key:
        node.keys[i + 1] = node.keys[i]
        node.values[i + 1] = node.values[i]
        i -= 1
    node.keys[i + 1] = key
    node.values[i + 1] = value
    node.num_keys += 1


def split_child(f, header, parent, i, child):
    t = MIN_DEGREE

    sibling = Node(header.next_block_id, parent.block_id)
    header.next_block_id += 1

    median_key = child.keys[t - 1]
    median_value = child.values[t - 1]
    for j in range(t - 1):
        sibling.keys[j] = child.keys[j + t]
        sibling.values[j] = child.values[j + t]

    for j in range(t):
        sibling.children[j] = child.children[j + t]
        child.children[j + t] = 0

    for j in range(t - 1, MAX_KEYS):
        child.keys[j] = 0
        child.values[j] = 0
    child.num_keys = t - 1
    sibling.num_keys = t - 1

    for j in range(parent.num_keys, i, -1):
        parent.keys[j] = parent.keys[j - 1]
        parent.values[j] = parent.values[j - 1]
    for j in range(parent.num_keys + 1, i + 1, -1):
        parent.children[j] = parent.children[j - 1]
    parent.keys[i] = median_key
    parent.values[i] = median_value
    parent.children[i + 1] = sibling.block_id
    parent.num_keys += 1

    write_node(f, child)
    write_node(f, parent)
    write_node(f, sibling)
    write_header(f, header)

    moved = [c for c in sibling.children if c != 0]
    return sibling.block_id, moved


def adopt_children(f, parent_id, child_ids):
    for block_id in child_ids:
        node = read_node(f, block_id)
        node.parent_id = parent_id
        write_node(f, node)
        del node


def insert_pair(f, header, key, value):
    # returns False (and changes nothing) if the key is already in the tree
    if search(f, header.root_id, key) is not None:
        return False

    if header.root_id == 0:
        # empty tree: the new root goes at the end of the file
        root = Node(header.next_block_id)
        insert_in_leaf(root, key, value)
        write_node(f, root)
        header.root_id = root.block_id
        header.next_block_id += 1
        write_header(f, header)
        return True

    x = read_node(f, header.root_id)
    if x.num_keys == MAX_KEYS:
        new_root = Node(header.next_block_id)
        header.next_block_id += 1
        header.root_id = new_root.block_id
        new_root.children[0] = x.block_id
        x.parent_id = new_root.block_id
        sibling_id, moved = split_child(f, header, new_root, 0, x)
        del new_root, x
        adopt_children(f, sibling_id, moved)
        x = read_node(f, header.root_id)

    while not x.is_leaf():
        i = 0
        while i < x.num_keys and key > x.keys[i]:
            i += 1
        c = read_node(f, x.children[i])
        if c.num_keys == MAX_KEYS:
            sibling_id, moved = split_child(f, header, x, i, c)
            if key > x.keys[i]:
                next_id = sibling_id
            else:
                next_id = c.block_id
            del x, c
            adopt_children(f, sibling_id, moved)
            x = read_node(f, next_id)
        else:
            x = c
            del c

    insert_in_leaf(x, key, value)
    write_node(f, x)
    return True


def walk_pairs(f, root_id):
    if root_id == 0:
        return

    stack = [(root_id, 0)]
    while stack:
        block_id, i = stack.pop()
        node = read_node(f, block_id)
        if node.is_leaf():
            for j in range(node.num_keys):
                yield node.keys[j], node.values[j]
            del node
            continue
        if i > 0 and i - 1 < node.num_keys:
            yield node.keys[i - 1], node.values[i - 1]
        if i <= node.num_keys:
            stack.append((block_id, i + 1))
            stack.append((node.children[i], 0))
        del node


def read_csv_pairs(path):
    if not os.path.isfile(path):
        error("csv file '%s' does not exist" % path)
    pairs = []
    try:
        with open(path, "r", encoding="utf-8") as csv:
            for n, line in enumerate(csv, 1):
                line = line.strip()
                if line == "":
                    continue
                parts = line.split(",")
                if len(parts) != 2:
                    error("line %d of '%s' is not a key,value pair" % (n, path))
                key = parse_uint(parts[0].strip(), "line %d of '%s': key" % (n, path))
                value = parse_uint(parts[1].strip(), "line %d of '%s': value" % (n, path))
                pairs.append((n, key, value))
    except UnicodeDecodeError:
        error("csv file '%s' is not a text file" % path)
    return pairs


# ---------- commands ----------

def cmd_create(args):
    if len(args) != 1:
        error("usage: create <index file>")
    path = args[0]
    if os.path.exists(path):
        error("file '%s' already exists" % path)
    # "xb" only creates the file, it fails instead of overwriting
    with open(path, "xb") as f:
        write_header(f, Header())


def cmd_insert(args):
    if len(args) != 3:
        error("usage: insert <index file> <key> <value>")
    f, header = open_index(args[0])
    try:
        key = parse_uint(args[1], "key")
        value = parse_uint(args[2], "value")
        if not insert_pair(f, header, key, value):
            error("key %d is already in the index" % key)
    finally:
        f.close()


def cmd_search(args):
    if len(args) != 2:
        error("usage: search <index file> <key>")
    f, header = open_index(args[0])
    try:
        key = parse_uint(args[1], "key")
        value = search(f, header.root_id, key)
    finally:
        f.close()
    if value is None:
        error("key %d not found" % key)
    print("%d,%d" % (key, value))


def cmd_load(args):
    if len(args) != 2:
        error("usage: load <index file> <csv file>")
    index_path, csv_path = args
    f, header = open_index(index_path)
    with f:
        for n, key, value in read_csv_pairs(csv_path):
            if not insert_pair(f, header, key, value):
                print("Warning: line %d of '%s': key %d is already in the index"
                      % (n, csv_path, key), file=sys.stderr)


def cmd_print(args):
    if len(args) != 1:
        error("usage: print <index file>")
    f, header = open_index(args[0])
    with f:
        for key, value in walk_pairs(f, header.root_id):
            print("%d,%d" % (key, value))


def cmd_extract(args):
    if len(args) != 2:
        error("usage: extract <index file> <output file>")
    index_path, output_path = args
    f, header = open_index(index_path)
    with f:
        if os.path.exists(output_path):
            error("file '%s' already exists" % output_path)
        try:
            with open(output_path, "x", encoding="utf-8") as output:
                for key, value in walk_pairs(f, header.root_id):
                    print("%d,%d" % (key, value), file=output)
        except FileExistsError:
            error("file '%s' already exists" % output_path)


COMMANDS = {
    "create": cmd_create,
    "insert": cmd_insert,
    "search": cmd_search,
    "load": cmd_load,
    "print": cmd_print,
    "extract": cmd_extract,
}


def main():
    if len(sys.argv) < 2:
        error("usage: project3 <command> [arguments]")
    command = sys.argv[1]
    if command not in COMMANDS:
        error("unknown command '%s'" % command)
    try:
        COMMANDS[command](sys.argv[2:])
        sys.stdout.flush()
    except BrokenPipeError:
        with open(os.devnull, "wb") as sink:
            os.dup2(sink.fileno(), sys.stdout.fileno())
    except OSError as exc:
        error(str(exc))


if __name__ == "__main__":
    main()
