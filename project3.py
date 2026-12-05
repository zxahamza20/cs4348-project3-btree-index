#!/usr/bin/env python3
# CS 4348 Project 3 - B-tree index file manager

# modularization coming in session 5

import os
import sys

BLOCK_SIZE = 512
MAGIC = b"4348PRJ3"
MIN_DEGREE = 10
MAX_KEYS = 2 * MIN_DEGREE - 1      # 19 key/value pairs per node
MAX_CHILDREN = 2 * MIN_DEGREE      # 20 child pointers per node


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
        self.root_id = root_id              # 0 means the tree is empty
        self.next_block_id = next_block_id  # where the next new node goes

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
        self.parent_id = parent_id          # 0 means this node is the root
        self.num_keys = 0
        self.keys = [0] * MAX_KEYS
        self.values = [0] * MAX_KEYS
        self.children = [0] * MAX_CHILDREN  # 0 means no child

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


COMMANDS = {
    "create": cmd_create,
}


def main():
    if len(sys.argv) < 2:
        error("usage: project3 <command> [arguments]")
    command = sys.argv[1]
    if command not in COMMANDS:
        error("unknown command '%s'" % command)
    COMMANDS[command](sys.argv[2:])


if __name__ == "__main__":
    main()