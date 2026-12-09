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

# 12-05-2026 2:06pm
Coding Session starts:
The code I am doing for this session is the storage layer of project3.py. It is the part that turns a header or a node into exactly 512 bytes and back, reads and writes blocks by id, and opens and creates index files.

- I put the sizes in constants (BLOCK_SIZE 512, MIN_DEGREE 10, MAX_KEYS 19, MAX_CHILDREN 20) and calculated MAX_KEYS and MAX_CHILDREN from MIN_DEGREE, so the 2t-1 and 2t rules from the B-tree definition are in the code and not just hardcoded numbers.

- to_bytes and from_bytes wrap n.to_bytes(8, "big") and int.from_bytes(b, "big"). Big-endian means the most significant byte comes first, so the number 1 is stored as seven 0x00 bytes and then 0x01. Having one helper for each direction means the format is written once, the same way the say() helper in Project 2 held the print format in one place.

- The header is magic (8 bytes) + root id (8) + next block id (8) = 24 bytes, and pack() pads it with zeros to 512 with ljust, because the spec says the rest of block 0 is unused but the block must still be full size.

- The node layout is 3 numbers (block id, parent id, key count) + 19 keys + 19 values + 20 children = 61 numbers = 488 bytes, padded to 512. unpack() reads the fields at the same offsets in the same order as pack() writes them. If the two orders ever differ, every field after the mistake is wrong, which is why I tested them together.

- Keys and values are stored in two separate arrays, not as pairs, because the spec puts all 19 keys first and then all 19 values. The key at index i goes with the value at index i.

- A new node has all children set to 0. Since block 0 is the header, 0 can never be a real node, so is_leaf() only has to check whether the first child is 0.

- read_block and write_block seek to block_id * 512. This is the whole idea of block storage, a block id is an address, and the byte offset is just the id times the block size, so the program can jump straight to any node without reading the ones before it. read_block also checks that it got a full 512 bytes, so a cut-off file gives an error instead of a crash later.

- read_node checks that the block id stored inside the node matches the id it was read from and that the key count is at most 19. That catches reading the wrong block or a corrupted file.

- open_index checks that the file exists, that the first 8 bytes are the magic number, and that the file size equals next_block_id * 512. New nodes are always appended at the end, so the file size and the next block id should always agree.

- create refuses if the file already exists, because the spec says it should fail instead of overwriting. I open the file with mode "xb", which only creates a new file. That way even if a file appeared between the check and the open, it would not be overwritten.

- main() uses a dictionary from command names to functions, so adding a command in later sessions is one line. An unknown command or missing arguments prints an error to stderr and exits with code 1.

The concepts I was aware of here are fixed-size blocks addressed by id, serializing a structure to bytes in an exact layout, big-endian byte order, and why 0 can mean "none" when block 0 is reserved.

# 12-05-2026 3:15pm
End entry:
I tested the file as of now by doing:

python3 project3.py create test.idx
ls -l test.idx
xxd test.idx | head -2
python3 project3.py create test.idx

This showed me that the file was 512 bytes, and the dump started with:
00000000: 3433 3438 5052 4a33 0000 0000 0000 0000  4348PRJ3........
00000010: 0000 0000 0000 0001 0000 0000 0000 0000  ................

That is the magic number, then the root id 0 (the tree is empty), then the next block id 1, all as 8-byte big-endian. The second create printed "Error: file 'test.idx' already exists" and left the file alone.

I also tested the node format by packing a node with block id 3, parent 1, two keys (15 and 20), two values (100 and 200) and child 7 at index 2, then unpacking it. The packed data was 512 bytes and every field came back the same. I also tested the errors: a text file named bad.idx was rejected as not a valid index file, a missing file gave a "does not exist" error, and no command, an unknown command, and create with no file name each gave an error with exit code 1.

I did not run into any real problems this session.

What this shows about file storage is that a file is just a long array of bytes, and the program puts structure on it. Splitting it into 512-byte blocks and numbering them makes a block id work like a pointer, except it points into the file instead of into memory. The B-tree will link its nodes with these block ids the same way an in-memory tree links nodes with references.

Next session:
I will add search and insert. Search starts at the root block and follows child ids down until it finds the key or reaches a leaf. For insert, I will only handle a root that is a leaf and not full, since splitting is session 3. I need to keep keys sorted inside a node by shifting the keys and values to the right, and decide what insert does with a duplicate key.

# 12-06-2026 1:55pm
Session 2:
Start Entry:

Thoughts since last session in ():
(Session 1 gave me the storage layer, so I can pack a header and a node into exactly 512 bytes, read and write blocks by id, and create an empty index file. This session is the first time the tree is actually used, so it adds search and insert. After re-reading the spec I confirmed that Session 1's layout matches it field for field.)

Search is the simpler of the two. It starts at the root block and, in each node, finds the first key that is not smaller than the one I am looking for. If it is equal, the search is done. Otherwise the child pointer at that same index is the subtree that holds keys between the two neighbours, so I follow it. A leaf has all child pointers at 0, and 0 means "none", so the walk ends there and the key is not in the tree. This is why the tree being shallow matters: with 19 keys per node, one block read rules out a lot of keys, so even a big tree needs only a few reads.

For insert I will only handle two cases this session, an empty tree (create the root at the next free block and put its id in the header) and a root that is a leaf and not full (insert in sorted order by shifting larger keys right). Splitting is Session 3. The risk I see is the header and the file getting out of sync. When a new node is added, both the node and the header's next block id have to be written, or the file size will not match what the header says.

The spec does not say what to do with a duplicate key. Allowing it would make search ambiguous, so I decided to reject it with an error and leave the file unchanged. I plan to do this by searching before inserting. That costs a few extra reads, but it means that when I add splitting, a rejected insert cannot have already split nodes in the file.

My plan for this session is to add parse_uint (the spec wants unsigned integers), search, insert_in_leaf, insert_pair, and the insert and search commands to project3.py.

The goal is that inserted keys come back from search with the right values, the keys are sorted inside the node no matter what order they went in, a duplicate leaves the file unchanged, and bad input gives an error.

# 12-06-2026 2:26pm
Coding Session starts:
The code I am doing for this session is search and insert for a tree that is just one leaf. In project3.py this is search(), insert_in_leaf(), insert_pair(), parse_uint(), and the cmd_insert and cmd_search commands.

- search() is a loop and not a recursive function. It holds only the current node and follows child ids down, so memory use does not grow with the depth of the tree. The spec says there can never be more than 3 nodes in memory, and this one only ever has one, so the loop already meets that limit before I need it. When a node is found, only the value is returned, not the node, so no node outlives the function.

- Inside a node, the search stops at the first key that is greater than or equal to the target. i is then both "where the key is" (if equal) and "which child to follow" (if not), because child i covers the keys smaller than key i. I did not need a separate case for leaves, since a leaf's child ids are all 0 and the loop ends when the child id is 0.

- insert_in_leaf() starts at the end of the node and moves every key and value that is larger than the new one one place to the right, then writes the new pair into the gap. The key and value arrays always move together, because key i belongs to value i. It only works on leaves, because moving keys without moving child pointers would break an internal node. Session 3 uses it for the leaf at the bottom of a descent.

- insert_pair() first calls search(). If the key is there it returns False and writes nothing, so a rejected insert cannot change the file. I chose that over checking on the way down because when splitting arrives, the descent will split full nodes before reaching the leaf, and a split can't be undone.

- For an empty tree, the new root is Node(header.next_block_id), which is block 1 for a fresh file. The order of the writes is node first, then header. The node write extends the file by 512 bytes and the header write says the new block exists, and open_index() checks that the two agree.

- For a root that is a leaf, the node is read, changed, and written back to the same block. The block id does not change, so the header does not need a rewrite.

- Two error() calls in insert_pair are temporary: a full root and a root that is not a leaf. They stop the program with a message instead of corrupting the tree. Session 3 replaces both with splitting.

- parse_uint() only accepts text that is ASCII digits and less than 2**64. I did not just use int(), because int("-5") and int(" 7") and int("1_000") all work in Python, and a negative number would crash to_bytes with a confusing message later. Checking first gives a clear error before the file is touched.

- cmd_insert and cmd_search check the file first (open_index) and then the numbers, which is the order the spec lists the errors. They close the file in a finally block so an error does not leave it open.

- search prints key,value (15,100), the same format extract will write. A key that is not found prints an error and exits with code 1.

The concepts I was aware of here are a block id as a pointer, 0 as the "none" pointer, a loop that keeps memory constant by holding one node at a time, keeping an array sorted by shifting, and an operation that must not change the file when it fails.

# 12-06-2026 4:11pm
End entry:
Search and insert work for a tree with one node. I tested with:
python3 project3.py create t.idx
python3 project3.py search t.idx 15
python3 project3.py insert t.idx 15 100
python3 project3.py insert t.idx 10 50
python3 project3.py insert t.idx 20 200
python3 project3.py insert t.idx 5 1
ls -l t.idx
xxd t.idx | head -2

The first search on the empty tree gave "key 15 not found" with exit code 1. After the four inserts the file was 1024 bytes (the header plus one node), and the header showed root id 1 and next block id 2. Reading block 1 back showed keys [5, 10, 15, 20] with values [1, 50, 100, 200], so the keys were sorted even though I inserted them as 15, 10, 20, 5. Searching for 5, 10, 15 and 20 printed the right pairs, and searching for 7 gave an error.

For the duplicate case I took an md5sum of t.idx, ran insert t.idx 15 999, and took the md5sum again. The command gave "key 15 is already in the index" and the checksums were identical, so the file was not touched. I also filled a new file with 19 keys in a scrambled order (19 3 11 7 1 ...). The node had 19 keys, they were sorted, and every value matched its key. Then I tried a 20th key and got the temporary "root is full" error with the file unchanged, which is where Session 3 will pick up. A key of 18446744073709551615 (the largest 8-byte value) went in and came back correctly.

For bad input I tried a non-number (abc), a negative number (-5), a number one too large for 8 bytes (2^64), a missing value, no key for search, a missing file, and a text file used as an index. Each gave an error with exit code 1, and the text file was not changed.

I did not run into any bugs this session. The one thing I caught while writing it was that int() is too forgiving for the unsigned numbers the spec asks for, which is why parse_uint exists.

What this shows about the B-tree is that searching is only a path from the root to one node, so the cost is the height of the tree and not the number of keys. It also showed me that keeping a node sorted is what makes that path work, because child i is only the right place to look if the keys around it are in order.

Next session:
I will add splitting, which is the main part of the B-tree. When a node has all 19 keys, it has to be split around its middle key, and that key moves up into the parent. I need to work out how to do this while holding at most 3 nodes (parent, full child, new sibling), and how to fix the parent field of the children that move to the new sibling, since each one is a separate block that has to be read, changed and written back one at a time.

# 12-07-2026 2:26pm
Session 3:
Start Entry:
Thoughts since last session in ():
(Session 2 gave me search and insert for a tree that is a single leaf. The problem is that a leaf can only hold 19 keys, and the 20th insert currently just stops with an error. This session replaces that error with splitting, which is the part that makes the structure a B-tree: it is what keeps every leaf at the same depth and every node at least about half full.)

My understanding of a split is that a full node with 19 keys is cut in three: the first 9 keys stay, the middle key (index 9) moves up into the parent, and the last 9 keys go to a new node. The parent gets one more key and one more child pointer, so the parent has to have room, which is the reason for the usual rule of splitting full nodes on the way down (before stepping into them) and not on the way back up. If I split on the way down, the parent of whatever I am about to split always has room, so I never have to go back up. That matters here because going back up would mean keeping the whole path from the root in memory, and the spec says no more than 3 nodes at a time.

A split touches exactly 3 nodes: the parent, the full child and the new sibling, which fits the limit exactly. The trouble is the sibling's children. When an internal node splits, half of its children move to the sibling, and each of those children has a parent field that still names the old node. Each one is a separate block, and loading one while holding the parent, the child and the sibling would be a 4th node. So I have to write the three nodes out, drop them, and only then fix the moved children one at a time.

The root is a special case because it has no parent to split from. When the root is full, I make a new empty root above it and split the old root as its child. That is the only way the tree gets taller, and it grows at the top, so all leaves stay at the same depth.

The risks I see are an off-by-one in shifting the parent's keys and children (the child pointers have one more slot than the keys), forgetting to update a parent field so a node points at the wrong parent, and secretly holding 4 nodes.

My plan for this session is to write split_child, adopt_children, and a new insert_pair that splits the root if needed and splits full children on the way down.

The goal is that inserting any number of keys in any order keeps the tree valid (sorted, all leaves at the same depth, correct parent pointers, nodes at least 9 keys full) and that the program never has more than 3 nodes in memory.

# 12-07-2026 2:58pm
Coding Session starts:
The code I am doing for this session is splitting in project3.py. It is split_child(), adopt_children() and a rewritten insert_pair(). The same explanations are written as comments above each part of the code.

- split_child() splits one full child of a parent that is not full. The child keeps its first 9 keys, the middle key moves up into the parent, and a new sibling gets the last 9. The parent, the child and the sibling are the 3 nodes in memory, which is exactly the limit from the spec, so the function never loads anything else.

- The sibling goes at the end of the file, so it takes header.next_block_id and the header's counter moves forward by one. Its parent is the same as the child's parent.

- The middle pair is read before anything moves, because it goes into the parent and not into either half. An internal node also gives its upper 10 child pointers to the sibling, and a leaf has none to give, so the same code splits both.

- The child's given-away keys are zeroed. The key count is what really matters, but a clean block is easier to read in a hex dump and easier to check in a test.

- Making room in the parent is the most careful part. Keys from index i shift right by one, and child pointers from i+1 shift right by one. A parent with n keys has n+1 children, so the two loops end at different places. Then the median goes in at key i and the sibling at child i+1, right after the child it was split from.

- The nodes are written child, parent, sibling, then header. The new root of a root split has a lower block id than its sibling, so with this order the file only ever grows from its current end.

- The sibling's children still name the old child as their parent, and I can't fix that inside split_child because loading one would make 4 nodes. So split_child returns the list of moved child ids, the caller drops its nodes, and adopt_children reads, changes and writes each one by itself.

- insert_pair does the search first. If the key exists it returns False before anything is written. With splitting on the way down, a split can't be undone, so the duplicate check has to come before any of them.

- A full root is handled before the loop. A new root is made above it, the old root's parent field points to the new root, and the old root is split as the new root's child. Then I del new_root and x on purpose, because Python only frees an object when nothing refers to it, and then fix the moved children.

- The loop keeps x as the current node and it is never full. It finds child i the same way search does, reads it, and if it is full splits it first. After the split the median is x.keys[i], so a key bigger than that goes to the sibling and a smaller key stays in the child. It can't be equal, because duplicates were rejected at the top.

- In the branch where nothing splits, x = c drops the old x, so the loop holds at most 2 nodes. In the split branch the del x, c leaves 0 nodes before adopt_children and then 1 afterward.

- The loop ends at a leaf that is not full, because it was checked on the way in, so insert_in_leaf from Session 2 can finish without further splitting.

The concepts I was aware of here are proactive (top-down) splitting, why the tree grows at the root and not at the leaves, the B-tree minimum and maximum fill (9 to 19 keys), pointer fix-ups on disk, and keeping the memory limit by controlling which variables are alive.

# 12-07-2026 4:49pm
End entry:
Splitting works. First I tested it with real commands, one process per insert:
python3 project3.py create cli.idx
for k in seq 1 19; do python3 project3.py insert cli.idx k ((k*10)); done
python3 project3.py insert cli.idx 20 200

Before the 20th insert the file was 1024 bytes (header and one node), and after it was 2048 bytes (the header and three nodes). The header showed root id 2 and next block id 4. I read the three blocks back: block 1 had keys 1 to 9 and parent 2, block 2 was the new root with the single key 10 and children [1, 3], and block 3 had keys 11 to 20 and parent 2. This is exactly what I expected: the full root split before the insert, key 10 (the middle) went up, and the new key 20 went into the right half. Searching for 1, 10, 11 and 20 gave the right pairs. A duplicate insert of key 10 gave an error and the md5sum of the file was the same before and after. I then added keys 21 to 60, one process per key, and the file had 7 blocks: the root had 5 keys (10, 20, 30, 40, 50) with 6 children, and every leaf had a parent pointing to block 2.

Then I wrote a separate checker script for much bigger tests. It inserts many keys and then walks the whole tree to verify. Keys sorted inside each node, every key inside the range given by its parent, all leaves at the same depth, every non-root node holds at least 9 keys, parent fields correct, every block reachable exactly once, unused slots zeroed, the file size equal to next block id times 512, and the contents equal to the sorted input. It passed for 19 keys (still one node), 20 keys, 300 ascending keys (3 levels), 5000 ascending keys (4 levels, 554 nodes), 3000 descending keys, three random sets of 4000 keys, and 3000 huge keys up to nearly 2^64. Duplicates were rejected in all of them. The checker also counted live Node objects while the inserts ran, and the most it ever saw at once was 3.

I did have one false alarm. My first run reported a peak of 4 nodes at 5000 keys. That was my checker, not the program. It walks the tree recursively and holds one node per level, so at height 4 it held 4. I moved the measurement to before the checker runs, and the peak was 3. To make sure the counter could actually catch a violation, I removed the del x, c line from a copy of the program and ran it again. The test failed with a peak above 3, so the counter does detect it, and the dels are what keep the program at 3.

What this shows about the B-tree is that the tree stays balanced without ever being rebalanced from the top, it only splits when a node is full, and the only thing that makes it taller is the root splitting. The height was 4 for 5000 keys, so a search is at most 4 block reads. It also showed me that the memory limit shapes the code: the straightforward way to fix the parent pointers would keep 4 nodes, so the code has to write things out and let go first.

Next session:
I will add print, load and extract, plus the rest of the error handling. The tricky part is the in-order traversal. A normal recursive traversal keeps every ancestor loaded, which breaks the 3-node limit, so I will keep a stack of block ids and re-read a node when I come back to it. For load I need to decide what to do with bad lines in the CSV, and extract must refuse to overwrite an existing file.

# 12-07-2026 11:56pm
Session 4:
Start Entry:
Thoughts since last session in ():
(Session 3 finished the tree: insert now splits full nodes on the way down, and a checker confirmed that the tree stays valid and that the program never holds more than 3 nodes. What is left is everything that reads the whole tree or reads from outside: print, load and extract, and the remaining error handling.)

Print and extract both need every pair in key order, and that is an in-order traversal. The textbook version is recursive: walk the first child, then visit the first key, then the next child, and so on. The problem is that a recursive walk keeps one node loaded per level of the tree while it is going down, and my tree can be 4 levels or more, so it would break the 3-node limit. So I plan to keep a stack of block ids, which are only numbers, and read a node again when I come back to it. It costs a few extra reads but it holds one node at a time. Because print and extract both need the same order, I want it written once as a generator that hands out pairs one by one, so neither command has to build a list of everything.

Load reads a csv file and inserts each line like the insert command. The question is what to do with a bad line. If load inserts as it reads and line 900 is bad, the first 899 are already in the index and the user has a half-loaded file. So I plan to read and check the whole csv first and only start inserting if every line is fine. Duplicates are a different case, since insert refuses them. I decided that load will skip a duplicate line with a warning and keep going, instead of stopping the whole load.

Extract has one special rule: if the output file exists, it must fail without touching it. I want to check the index first so a bad index does not leave an empty output file behind.

For the error handling, I want every mistake to end in one "Error: ..." line and exit code 1, with no Python traceback. The checks I know about (bad numbers, missing files, wrong argument counts) are already in place for create, insert and search, so I need them for load, print and extract too. For the ones I did not think of, like a folder that does not exist, I want one catch-all in main.

My plan for this session is to write walk_pairs, read_csv_pairs, the three new commands, and the error handling in main.

The goal is that print equals the sorted input, extract writes the same pairs, extracting and loading into a new index gives the same data back, a bad csv does not change the index, and every bad input gives an error and exit code 1.

# 12-08-2026 12:28am
Coding Session starts:
The code I am doing for this session is the traversal, the csv reader, the three commands and the error net in main(), all in project3.py. The same explanations are written as comments above each part of the code.

- walk_pairs() yields every pair in sorted order. A recursive walk would keep one node per level loaded, and the tree can be 4 or more levels tall, so it would break the 3-node limit. Instead I keep a stack of plain block ids and read each node again when I come back to it. It costs a few extra reads, but it holds one node at a time.

- A stack entry (block_id, i) means "children 0 to i-1 of this node are finished". When it is popped, key i-1 comes next in order, because it sits between child i-1 and child i. Then child i is visited, and the entry is pushed back as (block_id, i+1) so the walk comes back to it. A node with n keys has n+1 children, so key i-1 only exists while i-1 < n. That "< n" check was the one subtle spot, because the last child has no key after it.

- A leaf has no children, so all its keys are yielded at once and it is not pushed back.

- It is a generator, so nothing holds all the pairs: print writes one line at a time and extract writes one line at a time. An empty tree (root id 0) yields nothing, so print on an empty index prints nothing and is not an error.

- read_csv_pairs() reads and checks the whole csv before load changes the index, so a bad line 900 cannot leave lines 1 to 899 already inserted. The pairs are plain numbers in a list and not nodes, so this does not touch the 3-node limit.

- Blank lines are skipped, and spaces around the numbers and a Windows line ending are accepted. Anything that is not exactly two unsigned integers separated by a comma is an error that names the line number and the file. A csv that is not valid text gives its own error and not a decoding traceback.

- cmd_load opens the index once and reuses the same header for every insert, because insert_pair keeps the header in step with the file. The index is checked before the csv, which is the order the spec lists the errors in.

- In load, a duplicate key is skipped with a warning on stderr and the rest of the lines still go in. The spec says each line is inserted as with the insert command, and that command refuses duplicates, so skipping the line is the closest match without throwing away the other lines.

- cmd_print writes key,value per line, the same shape as search, and extract writes the same lines, so the three commands can be compared directly.

- cmd_extract checks the index first, so a bad index never leaves an empty output file. The output file is opened with mode "x", which only creates a new file and fails if one exists, so an existing file can never be modified, even if it appears between the check and the open. The exists check above it only gives a clearer message.

- main() catches OSError (a folder that does not exist, no permission, a path that is a directory) and prints the same "Error: ..." line with exit code 1, so the user never sees a traceback. The errors I check myself stay in their own functions where they can say exactly what was wrong, and this is the net for everything else.

- BrokenPipeError is a special case in main(). With "print index | head" the reader closes the pipe early, which is not a mistake, so it exits quietly. stdout is pointed at /dev/null first, because Python would print another error when it flushes at exit.

The concepts I was aware of here are in-order traversal without recursion, using an explicit stack of ids instead of the call stack, generators for streaming data, validating all input before changing anything, and creating a file only if it does not exist.

# 12-07-2026 1:58am
End entry:
All three commands work. I tested with a small csv that had a blank line, spaces around a pair and a Windows line ending:
python3 project3.py create a.idx
python3 project3.py load a.idx a.csv
python3 project3.py print a.idx
python3 project3.py extract a.idx out.csv
python3 project3.py extract a.idx out.csv

Print gave 5,1 / 10,50 / 15,100 / 20,200 in order, even though the csv had them as 15, 10, 20, 5. The first extract wrote the same four lines. The second extract printed "file 'out.csv' already exists" with exit code 1, and the md5sum of out.csv was identical before and after. For a round trip I created a new index b.idx, loaded out.csv into it, extracted it, and cmp showed the two csv files were identical. Print on a new empty index printed nothing and exited 0.

For bad csv files I made five, a letter as a key, a line with only one field, a line with three fields, a negative value, and a file with invalid bytes. Each gave an error that names the line and file (for example "line 3 of 'bad1.csv': key 'x' is not an unsigned integer") with exit code 1. The md5sum of the index was the same before and after all five, so nothing was inserted, even for bad1.csv where lines 1 and 2 were fine. A csv with duplicates (key 10 which was already there and key 30 twice) printed two warnings, inserted key 30 once, and exited 0.

For other errors I tried a missing csv, a missing index, a text file used as an index (for print, extract and load, and the extract left no output file behind), the wrong number of arguments for each command, an uppercase command, a folder used as an index and as a csv, an output file in a folder that does not exist, and create in a folder that does not exist. Each gave one "Error:" line and exit code 1, and none gave a traceback.

For a bigger test I generated 3000 random pairs and loaded them (0.2 seconds). The output of print was byte for byte the same as the csv sorted numerically, and extract matched print. I also reran the Session 3 checker with a walk test added to it. For every tree from 19 to 5000 keys, up to 4 levels, walk_pairs returned exactly the sorted pairs, and the most nodes alive at once was 2 during the walk and 3 during inserts.

The problem I ran into was with the pipe:
"print big.idx | head -2" showed the first two lines and then "Error: file error: Broken pipe", because head closes the pipe early and my new catch-all treated that as a mistake. I added a separate case for BrokenPipeError that exits quietly, and pointed stdout at /dev/null so Python does not complain again when it flushes. I also noticed my csv errors named the file for some mistakes and not for others, so I made them all say the line and the file.

What this shows about the B-tree is that the sorted order comes for free from the structure. The traversal only has to follow the pattern child, key, child, key, child, and the output is already sorted with no sorting step. It also showed me how much the 3-node limit changes ordinary code: even something as simple as an in-order walk has to be written with an explicit stack of block ids, which is how real database code works when it can't load the tree.

Next session:
This will be the last one. I will run the grader's testing.sh against the reference implementation, load big random sets and compare print with the sorted input, write the README (how to run it, the commands, the file format, and the 3-node limit), and get git status clean. I also want to double check the places where the spec is silent (what print and search print, and what a duplicate does) against what the reference does.

# 12-09-2026 12:28am
Session 5:
Start Entry:
Thoughts since last session in ():
(All six commands work now, and the tree has been checked in bigger and bigger tests. What is left is the part my Project 2 devlog said I should have done earlier, which is a proper test file, and then the README, the cleanup and getting the repository ready to hand in. I have nothing to compare my output against. That means I have to be more careful about what the spec leaves open.)

Going back over the spec, three things are my own decisions and not rules, what print and search output look like (I use key,value, the same as the csv that extract writes), what happens to a duplicate key (refused with an error, nothing changes), and what load does with a duplicate line (skip it with a warning). I also want to look at the error handling again with the rubric in mind, which says the program should handle any errors in user input.

For the testing I want one script that anyone can run with one command and that runs the real program the way a user would. The checks I want are the ones that could actually catch a bug in the B-tree, so not just "the output looks right". I plan to check every rule of a B-tree on the whole file, count the nodes alive at once to prove the 3-node limit, and check the exact bytes after the first split. Then I want to break my own code on purpose to see if the tests notice.

I also want to look for things that could fail on a different computer. The grader may not have the same Python version as mine, so I will check that I am not using anything new.

My plan for this session is to write test_project3.py, fix anything it finds, add a usage comment to the top of project3.py, write the README and .gitignore, and make sure git status is clean and the zip has the .git folder.

The goal is that one command runs all the tests and they pass, and the repository has the source, the tests, the README and the devlog all tracked.

# 12-09-2026 1:20am
Coding Session starts:
The code I am doing for this session is test_project3.py, plus two small changes to project3.py (a usage comment at the top and a fix in parse_uint). The same explanations are written as comments above each part of the test code.

- check() counts passes and failures and does not stop at the first failure. In the earlier projects I found problems one at a time by reading output, and this way one run lists everything that is wrong, with a label that says what failed.

- run() starts the real program as its own process and returns the exit code, stdout and stderr. Testing through the command line means each run starts with nothing in memory and has to find everything in the file, which is how a user and the grader will use it.

- md5() is how I check that a file must remain unmodified. A checksum before and after is stronger than only checking that an error message was printed.

- The node counter wraps Node.__init__ and adds a __del__ in the test program only, so the count goes up when a node is created and down when Python frees it. It is exact because Python frees an object as soon as nothing refers to it. It measures peak nodes alive during insert, print and search, and it is the thing that showed me the del lines in insert_pair are needed.

- validate_tree() walks the whole file and checks every B-tree rule: keys sorted and unique, keys inside the range their parent allows, all leaves at the same depth, every node except the root holds 9 to 19 keys, unused slots are zero, child pointers match the key count, parent fields are right, every block is reachable exactly once, and the file size matches the header. The node peak is always taken before it runs, because it is test code and holds many nodes.

- test_basic_commands covers the rules that are easy to get wrong: create refuses an existing file, a text file or an empty file or a folder is rejected by every command, numbers must be unsigned (it tries -5, 1.5, an empty string, " 7", 1_000, 0x10 and 2^64), and every mistake is one Error line with exit code 1 and no traceback.

- test_first_split pins down the exact layout after the 20th insert: key 10 in a new root at block 2, keys 1 to 9 in block 1, keys 11 to 20 in the new block 3, parents set, and the header at root 2 and next block 4. It is the one test that would catch an off-by-one in the median or the child pointers.

- test_big_trees builds trees of 2000 to 3000 keys in the same process, in ascending, descending, random and huge-key order. Ascending order only splits the right edge of the tree, descending only the left, and random splits everywhere, so together they go through every path in split_child. The random sets use a fixed seed so a failure can be repeated.

- test_load_print_extract uses a csv with a blank line, spaces and a Windows line ending, and checks that print is sorted, extract matches print, extract refuses to overwrite, and extract then load then extract gives an identical file. Seven kinds of bad csv (including a bad last line and invalid bytes) must each fail and leave the index checksum unchanged, and duplicate lines must be skipped while the others still go in.

- test_big_load loads 3000 random pairs from a csv with the real command and compares print and extract with the csv sorted by key. That is the check I would do by eye on a small input, at a size where the tree has three levels.

- In project3.py, parse_uint no longer uses str.isascii(), which only exists in Python 3.7 and later. It now checks that every character is one of 0 to 9, which works on any Python 3 and also rejects the digits from other scripts that isdigit() accepts.

- The usage comment at the top of project3.py lists the six commands and says the program never holds more than 3 nodes, so someone opening the file sees what it does first.

The concepts I was aware of here are testing against the rules of a data structure and not only the output, counting live objects to check a memory limit, checksums to prove a file was not touched, and mutation testing: breaking the code on purpose to see if the tests notice.

# 12-09-2026 2:43am
End entry:
All the work is done and tested. python3 test_project3.py runs 179 checks in about 5 seconds and all of them pass. The five large trees (ascending, descending, two random sets and one with huge keys, 2000 to 3000 keys each) were all valid B-trees of height 3 or 4, the most nodes alive at once was 3 during insert and 2 during print, and search found every key I sampled.

To find out if the tests are good and not just green, I broke project3.py on purpose in eight ways and ran them again. Six were caught: removing the del x, c lines in insert_pair (5 checks failed, because the program held 4 nodes), skipping adopt_children (6 failed, wrong parent pointers), using the wrong median (29 failed), removing the duplicate check (13 failed), a traversal that drops the last key of each node (7 failed), and accepting negative numbers (8 failed). Two were not caught, and neither was a gap in the tests. I changed extract's open mode from "x" to "w", but the os.path.exists check just above it still stops the overwrite, so the "x" is only a second line of defense. The other mutation I wrote was a no-op by mistake.

The problem I found this session was a portability one. parse_uint used str.isascii(), which does not exist before Python 3.7, so the program could crash with an AttributeError on an older Python on the grader's machine even though it ran fine on mine. I replaced it with a check that every character is 0 to 9 and added a test for it. I also removed a leftover junk line from the test file that I had left in while writing it.

I could not compare against the reference implementation, because it was not given to us, so the choices the spec leaves open are my own and are written in the README: key,value as the output format for search, print and extract, an error for a duplicate insert, and skip-with-warning for a duplicate line in load. If the grader expects something different, each is a one-line change.

What this project showed me is that the hard part of a file-based data structure is not the algorithm, it is keeping the file and the memory in step. The B-tree itself is standard, but every rule (blocks of 512 bytes, 0 as "none", at most 3 nodes in memory) turned a textbook function into something with an order of operations: write the nodes, then drop them, then fix the pointers. Compared to Project 2, where the hangs came from a missing release, here a mistake does not hang, it quietly leaves a wrong parent pointer or a missing key in the file, which is why the checker that validates the whole tree was more useful than reading output.

This is the last session. What I would do differently is write the test script at the start of Session 3 instead of at the end, because the throwaway checker I used in Sessions 3 and 4 was what found the real problems, and I should have kept it from the beginning. This time I wrote the checker before I needed it for the big trees, which is better than in Project 2 where I did it last, but I still would have saved time by starting with it.