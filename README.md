# Project 3: B-tree index file

A command-line program that stores key/value pairs in a B-tree inside an index file.
Written in Python 3 for CS 4348. Every run does one command, reads only the blocks it
needs, writes back what changed, and exits.

## Usage

    python3 project3.py create  <index file>
    python3 project3.py insert  <index file> <key> <value>
    python3 project3.py search  <index file> <key>
    python3 project3.py load    <index file> <csv file>
    python3 project3.py print   <index file>
    python3 project3.py extract <index file> <new csv file>

(`./project3.py ...` also works.) Keys and values are unsigned integers up to 2^64 - 1.
Commands are lowercase.

| Command | What it does |
|---|---|
| `create` | Makes a new empty index. Fails if the file exists; the file is not touched. |
| `insert` | Adds one pair. A key that is already in the index is an error and nothing changes. |
| `search` | Prints `key,value`. Prints an error and exits with code 1 if the key is not there. |
| `load` | Inserts every `key,value` line of a csv. The whole csv is checked first, so one bad line means nothing is inserted. Duplicate keys are skipped with a warning on stderr. Blank lines and spaces around numbers are allowed. |
| `print` | Prints every pair as `key,value`, one per line, in key order. |
| `extract` | Writes every pair in the same format to a new file. Fails if the file exists; the file is not touched. |

Every error prints `Error: ...` to stderr and exits with code 1. Index files that are
missing or invalid (wrong magic number, wrong size) are rejected by every command.

## File format

The file is split into 512-byte blocks, numbered from 0. All numbers are 8-byte
big-endian integers. Unused space in a block is zero.

- **Block 0, the header:** magic number `4348PRJ3`, id of the root block (0 = empty tree),
  id of the next block to be added.
- **Every other block is one node:** its own block id, its parent's block id (0 = root),
  number of keys, 19 keys, 19 values, 20 child block ids (0 = no child).

Block 0 is always the header, so 0 can safely mean "none". New nodes are always appended
at the end of the file, and nodes are never deleted.

## How it works

- The tree has minimal degree 10: up to 19 keys and 20 children per node, and every node
  except the root keeps at least 9 keys.
- **Insert** splits full nodes on the way down (CLRS style). A full node is split before
  stepping into it, so a split never has to go back up the tree. A full root is split under a
  new root, which is the only way the tree gets taller.
- **At most 3 nodes are in memory at any time.** A split holds the parent, the full child
  and the new sibling. The children that move to the new sibling get their parent field
  fixed afterwards, one at a time, after the other nodes are dropped. `print` and `extract`
  walk the tree with a stack of block ids instead of recursion, and `search` holds one node.
- `insert` and `load` search for the key first, so a refused duplicate never splits anything.

## Testing

    python3 test_project3.py

Runs about 180 checks in a few seconds: command behavior and error handling, the exact
block layout after the first split, trees of up to 3000 keys built in ascending, descending
and random order (checked for every B-tree rule), and a count of the nodes alive at once
(never more than 3). It also does a 3000-pair load, print and extract comparison.

## Files

- `project3.py` - the program
- `test_project3.py` - the tests
- `devlog.md` - development log, 5 sessions
- `README.md` - this file