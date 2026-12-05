# 12-05-2026 1:35pm
Session 1:
Start Entry:
This is my first entry for Project 3. The project is a single command-line program that manages a B-tree stored in an index file. It supports six commands: create, insert, search, load, print and extract. Every run does one command, reads only the blocks of the file it needs, writes back what changed, and exits, so the tree has to live in the file and not in memory.

The big difference from Projects 1 and 2 is that this project is about storage instead of concurrency. In Project 1 the data moved between processes through pipes, and in Project 2 it lived in shared memory between threads. Here the data lives on disk, and memory is only a small window into it. The spec says the program can never have more than 3 nodes in memory at once, which is the same idea as a real database or file system that cannot load the whole disk into RAM.

My understanding of a B-tree is that it is a balanced search tree where each node holds many keys instead of one. With minimal degree t = 10, a node holds up to 2t-1 = 19 keys and has up to 2t = 20 children. Because each node is wide, the tree stays very shallow, so finding a key only needs a few block reads. That is the reason B-trees are used for disk: reading one 512-byte block costs about the same whether it holds 1 key or 19, so packing many keys into one block saves reads. All leaves are at the same depth, and the tree grows upward from the root when the root splits, not downward like a binary search tree.

The file is split into 512-byte blocks. Block 0 is the header, with the magic number "4348PRJ3", the block id of the root (0 if the tree is empty), and the next free block id. Every other block is one node, with its block id, its parent's block id, the number of keys, 19 keys, 19 values and 20 child block ids. Every number is an 8-byte big-endian integer. Since the header is always block 0, a node can never be block 0, so 0 can safely mean "none" for the root, a parent, or a child.

The biggest risks I see are getting the byte layout wrong (one wrong offset shifts every field after it), and later the 3-node limit, since a normal recursive B-tree keeps every node on the path in memory.

I am using Python again because int.to_bytes and int.from_bytes handle big-endian 8-byte integers directly, I used it for Project 2, and file I/O with seek and read is simple in it.

My overall plan is 5 sessions: 
(1) the file format and create, 
(2) search and insert into a root that is a leaf, 
(3) node splitting, 
(4) print, load, extract and error handling, 
(5) testing and README.

My plan for this session is to write project3.py with the constants, the byte helpers, the header and node classes that pack and unpack a 512-byte block, block read and write functions, a check that a file is a valid index, and the create command.

The goal is that create makes a 512-byte file with the right header, refuses to overwrite an existing file, and a node packs to 512 bytes and unpacks back to the same values.