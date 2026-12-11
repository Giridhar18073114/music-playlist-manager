# Project Report

## 1. Project Title

**Music Playlist Manager Using Linked List in C**

## 2. Abstract

This project is a responsive music playlist web application built with HTML, CSS, JavaScript, and Python Flask. Its actual playlist data and operations are implemented in C using a singly linked list. Flask sends JSON-lines commands to one persistent C process. Users can add, play, search, update, delete, reverse-display, and clear songs, and view playlist statistics. The C program uses `malloc()` and `free()` for song nodes and a stack of node pointers for reverse display. This project demonstrates how a DSA implementation can be integrated into a full-stack application without moving the core logic out of C.

## 3. Introduction

A playlist changes as a user adds, removes, or selects songs. A linked list is useful for representing a changing collection because each item is stored in a node connected to the next item. Unlike a fixed-size array, the list does not reserve a fixed number of song slots in advance. This project presents that C linked list through a modern browser dashboard. Flask handles the web requests and input validation, while C owns the playlist nodes and performs the DSA operations.

## 4. Problem Statement

Create a beginner-friendly full-stack application whose playlist operations genuinely execute in C. The system must let users manage songs in a web interface, send JSON requests through Flask to the C process, demonstrate linked-list and stack operations, safely release allocated memory, and handle empty playlists and invalid input.

## 5. Objectives

- Implement a singly linked list of song nodes.
- Allocate and free nodes dynamically.
- Add, display, search, play, update, and delete songs.
- Traverse the list to calculate playlist statistics.
- Use a stack to display songs in reverse order.
- Validate user input and handle empty-list cases.
- Demonstrate time and space complexity of the main operations.

## 6. Existing System

A simple array-based playlist usually has a fixed capacity or needs a larger array and copying when it becomes full. Removing an item may also require shifting later array elements. A paper list or a basic text list does not provide interactive search, playback selection, or automatic memory management.

## 7. Proposed System

The proposed system stores each song in a dynamically allocated C node. Nodes are joined by `next` pointers and accessed from the `head` pointer. The browser presents the playlist and DSA visualization; Flask validates requests and exchanges JSON-lines messages with the C process. Songs are appended in input order, assigned unique increasing IDs, and traversed when an operation needs to examine the playlist. Reverse display temporarily stores node pointers in a C stack. A console mode is also retained for a simple standalone demonstration.

## 8. Hardware Requirements

- Any ordinary desktop or laptop computer.
- A keyboard, browser, and terminal/console.
- A small amount of memory for the C program and playlist.

No special audio hardware is required: "Play" displays the selected song details and simulates playlist navigation; it does not play audio.

## 9. Software Requirements

- Windows, Linux, or macOS.
- Python 3.9 or newer and Flask.
- GCC or another C99-compatible C compiler.
- A modern web browser and terminal.

Install Python dependencies and start the web application:

```sh
python -m pip install -r requirements.txt
python app.py
```

Flask compiles `main.c` to the playlist service executable when required. For the standalone C console mode, compile with `gcc -std=c99 -Wall -Wextra -Wpedantic main.c -o music_playlist_manager` (on Windows, use an `.exe` suffix).

## 10. Data Structures Used

1. **Singly linked list:** The primary structure; each `Song` node points to the next song.
2. **Stack:** A temporary array of node pointers used for last-in, first-out reverse display.
3. **Pointers:** `head` identifies the first node, `currentSong` tracks the selected/playing node, and each node's `next` connects to its successor.

## 11. Explanation of Linked List

A linked list is a sequence of nodes connected by pointers. The first node is reached through `head`; the last node's `next` pointer is `NULL`. To visit a song, the program follows `next` pointers from the head until it reaches the required node or the end.

Adding a node requests memory for just that node, so the list can grow as memory is available instead of being restricted to a predeclared array capacity. Deletion reconnects the previous node to the deleted node's successor and frees the removed node. The list still requires traversal to find a particular ID, and each node uses extra memory for its pointer.

## 12. Node Structure

The implementation uses this structure:

```c
typedef struct Song {
    int id;
    char name[100];
    char artist[100];
    char album[100];
    int durationSeconds;
    struct Song *next;
} Song;
```

The fixed character arrays limit each text field to 99 bytes plus the terminating `'\0'` (the web API validates the UTF-8 byte length). `durationSeconds` stores the duration as a positive number of seconds. The `next` field stores the address of the next song or `NULL` for the last node.

## 13. System Architecture

```text
Browser UI (HTML, CSS, JavaScript)
  |
  | HTTP JSON
  v
Flask web server (app.py)
  |
  | JSON Lines over stdin/stdout
  v
Persistent C service (main.c --json)
  |
  +-- Linked-list operations
  |-- Add / Display / Search / Play / Update / Delete
  |-- Reverse display (temporary stack)
  |-- Statistics / Clear
  |
  +-- head -> [Song node] -> [Song node] -> ... -> NULL
```

The browser sends an action as JSON to Flask. Flask validates the fields and writes a JSON-lines command to the C process. C performs the operation on the linked list and returns a JSON snapshot containing songs, statistics, and the current song ID. Flask returns that snapshot to the browser. A lock ensures requests do not interleave on the shared C process.

## 14. Algorithms for Each Operation

### 14.1 Add Song

1. Flask validates the name, artist, album, and positive duration, then sends them to C.
2. C checks that another ID can be assigned and allocates a node using `malloc()`.
3. Assign the next unused ID and set `next` to `NULL`.
4. Traverse to the tail and link the new node there.
5. Increase the next ID, unless the maximum integer ID has been used.
6. Return the updated playlist as JSON. If allocation fails, report the error without changing the list.

### 14.2 Display Playlist

1. If `head` is `NULL`, report an empty playlist.
2. Set a traversal pointer to `head`.
3. Print each node's ID, name, artist, album, and formatted duration.
4. Follow `next` until `NULL`.
5. Print the total number of songs.

### 14.3 Play Song by ID

1. Check for an empty list.
2. Read a valid positive song ID.
3. Traverse from `head` until the ID matches or the pointer becomes `NULL`.
4. If found, set `currentSong` to that node and display it; otherwise report no match.

### 14.4 Play Next Song

1. Check for an empty list.
2. If no current song is selected, set it to `head`.
3. Otherwise, move to `currentSong->next` if it exists.
4. If the current song is last, wrap to `head`.
5. Display the selected song.

### 14.5 Search Song

1. Check for an empty list and read a non-empty query.
2. Traverse every node.
3. Compare the query with the song name and artist, ignoring letter case; partial matches are accepted.
4. Display all matches, or report that none were found.

### 14.6 Delete Song

1. Check for an empty list and read a valid song ID.
2. Use a pointer-to-pointer to find the link that points to the matching node.
3. If not found, report that result.
4. Replace that link with the deleted node's `next` pointer.
5. If the deleted node was current, select its successor or the new head.
6. Free the removed node.

### 14.7 Update Song

1. Check for an empty list and find the node by ID.
2. Read and validate new values for all song fields.
3. Copy the new values into the node only after all inputs have been accepted.
4. Keep its ID unchanged.

### 14.8 Display Playlist in Reverse

1. Count the nodes; report an empty list if there are none.
2. Allocate a temporary stack large enough for the node pointers.
3. Traverse the linked list and push each pointer onto the stack.
4. Pop and display pointers until the stack is empty.
5. Free the stack storage. The linked-list links are not modified.

### 14.9 Playlist Statistics

1. Traverse the list, counting nodes and adding each duration to a `long long` total.
2. Display the count, formatted total duration, and current song (or `None`).

### 14.10 Clear Playlist

1. While `head` is not `NULL`, save the first node.
2. Move `head` to the saved node's successor.
3. Free the saved node.
4. Set `currentSong` to `NULL` and report how many nodes were removed.

### 14.11 Exit

Clear all remaining nodes, then exit successfully. If standard input ends unexpectedly, the program also clears the list before exiting.

## 15. Flowchart

```mermaid
flowchart TD
    A([User action]) --> B[Browser sends JSON request]
    B --> C[Flask validates action and fields]
    C --> D{Valid request?}
    D -- No --> E[Return JSON error to browser]
    D -- Yes --> F[Send JSON line to persistent C process]
    F --> G{C operation}
    G --> H[Linked-list traversal or update]
    G --> I[Stack-based reverse display]
    G --> J[Allocate or free nodes]
    H --> K[Build JSON playlist snapshot]
    I --> K
    J --> K
    K --> L[Flask returns JSON response]
    L --> M[Browser updates dashboard]
```

## 16. Source Code Explanation

`main.c` contains the shared C linked-list implementation. Run it without arguments for the standalone console menu, or pass `--json` for the persistent JSON-lines service used by Flask.

- `Song` defines the linked-list node.
- Shared helpers allocate, append, find, unlink, update, and free nodes.
- `display_reverse()` and the JSON `reverse` action use a temporary stack of pointers.
- `app.py` provides Flask routes, validates web input, and manages the C subprocess.
- `templates/index.html` defines the dashboard; `static/css/style.css` styles it; `static/js/app.js` handles browser interactions and renders JSON responses.
- `tests/test_web_app.py` tests the real C service through Flask's test client.

Web input is checked for valid types, non-empty text, maximum field size, and positive duration. The C console mode also validates menu and song inputs. Playlist nodes are freed on deletion, clear, and orderly process shutdown.

## 17. Sample Input and Output

The captured example in `sample_output.txt` adds two songs, displays them, plays a selected song, advances to the next song, prints the reverse order, and displays statistics. For that example, 200 seconds plus 215 seconds is displayed as `06:55`.

Example:

```text
Total songs: 2
Total playlist duration: 06:55
Currently playing: Save Your Tears - The Weeknd (ID 2)
```

## 18. Test Cases

The following expected results use the program's actual messages. In tests involving IDs, IDs are assigned in order starting at 1 and are not reused after deletion or clearing.

| No. | Test | Expected output/result |
|---:|---|---|
| 1 | Add multiple songs | Each addition reports `Song added successfully with ID 1.` then ID 2, ID 3, and so on. |
| 2 | Display an empty playlist | `The playlist is empty. Add a song to get started.` and `Total songs: 0`. |
| 3 | Play a selected existing song | `Now playing:` followed by the requested song's details. |
| 4 | Play the next song | Displays the successor; if the last song is current, displays the first song. |
| 5 | Search for an existing song or artist | Prints matching song details and `Found N matching song(s).` |
| 6 | Search for a nonexistent term | `No songs matched "NoMatch".` (with the entered term substituted). |
| 7 | Delete an existing song | `Deleted song: <name> (ID <id>).`; the song is no longer listed. |
| 8 | Delete a nonexistent ID | `No song found with ID <id>.` |
| 9 | Update song details | `Song ID <id> updated successfully.`; display shows the new values. |
| 10 | Display songs in reverse | Songs are printed from the last-added node to the first-added node. |
| 11 | Clear a non-empty playlist | `Playlist cleared. Removed N song(s).`; subsequent statistics show zero songs. |
| 12 | Enter invalid menu input | Nonnumeric text or an out-of-range choice prints `Please enter a whole number from 1 to 11.` and prompts again. |

The standalone C program was compiled and run with scripted input covering the listed console paths. The Flask integration suite was also run against the real C JSON-lines process and covered dashboard rendering, state loading, add, search, reverse order, play-next wrapping, delete, update, clear, invalid data, missing IDs, and UTF-8 song names. The sample session was captured from a separate console run.

```sh
gcc -std=c99 -Wall -Wextra -Wpedantic -Wconversion -Wshadow -O2 main.c -o playlist_service
python -m unittest discover -s tests -t . -v
```

The C compiler used for verification was GCC 6.3.0 (MinGW). The Flask tests ran with Python 3.14 and Flask 3.1.

## 19. Time Complexity Analysis

Let `n` be the number of songs.

| Operation | Time complexity | Explanation |
|---|---:|---|
| Add song | O(n) | Traverses to the tail before appending. |
| Display playlist | O(n) | Visits each node once. |
| Play selected song | O(n) | May search the full list by ID. |
| Play next song | O(1) | Follows one pointer, or wraps directly to `head`. |
| Search song | O(n) | Checks each node; name/artist field lengths are bounded. |
| Delete song | O(n) | May traverse to locate the ID; unlinking itself is O(1). |
| Update song | O(n) | May traverse to locate the ID. |
| Reverse display | O(n) | One traversal to push and one stack pop per node. |
| Statistics | O(n) | Traverses to count and sum durations. |
| Clear playlist | O(n) | Frees each node once. |

The playlist uses O(n) memory for its nodes. Reverse display additionally uses O(n) temporary pointer storage.
The web service returns a complete playlist snapshot after each operation, so JSON snapshot generation and transfer also take O(n) time.

## 20. Advantages

- The playlist can grow and shrink dynamically, within available memory.
- Adding and removing a node does not require shifting an array.
- The program demonstrates core DSA operations in a visible way.
- Song IDs make selection independent of list position.
- Memory is explicitly released on deletion, clear, and exit.
- The implementation is split into small, named functions.

## 21. Limitations

- The web application is a playlist navigation demonstration and does not play audio.
- Playlist data is held in the C process memory and resets when the server stops.
- Recently played history is held in the active browser session.
- Finding a song by ID requires a traversal.
- A singly linked list only moves forward; wrapping to the first song is handled by the playback function.
- Each text field has a maximum length of 99 UTF-8 bytes.
- Duration is entered as seconds rather than a minutes-and-seconds pair.

## 22. Real-World Applications

- Music and video playlists.
- Image viewers that move through a collection.
- Task lists where items are inserted or removed dynamically.
- Navigation through sequential records.
- Managing queues of dynamically changing items.

## 23. Future Enhancements

- Save and load playlist data from a file.
- Integrate an audio library to play real music.
- Add a doubly linked list for backward navigation.
- Add sorting by song name or artist.
- Add a graphical user interface.
- Allow editing one field at a time and confirm before clearing.

## 24. Conclusion

The project demonstrates how a singly linked list can represent a playlist whose size changes at runtime and how a C DSA implementation can power a modern web interface. It includes insertion, traversal, searching, deletion, update, and memory cleanup. A stack adds reverse-order display without modifying the list. The application and integration tests provide a practical example of basic DSA concepts using C with Flask, HTML, CSS, and JavaScript.

## 25. References

1. Brian W. Kernighan and Dennis M. Ritchie, *The C Programming Language*, 2nd edition.
2. Ellis Horowitz, Sartaj Sahni, and Susan Anderson-Freed, *Fundamentals of Data Structures in C*.
3. ISO/IEC 9899, *Programming Languages - C* (C language standard).
4. GCC documentation, *Using the GNU Compiler Collection*.

## Viva Questions and Answers

1. **What is a data structure?**  
   A data structure is a way of organizing data so that it can be accessed and changed efficiently.

2. **What is a linked list?**  
   It is a sequence of nodes connected using pointers.

3. **What is a node?**  
   A node is one linked-list item. Here it stores song information and a pointer to the next node.

4. **What is dynamic memory allocation?**  
   It is requesting and releasing memory while a program is running.

5. **What does `malloc()` do?**  
   `malloc()` requests a block of memory and returns its address, or `NULL` if it cannot allocate memory.

6. **What does `free()` do?**  
   `free()` returns previously allocated memory so it can be reused.

7. **What is the difference between arrays and linked lists?**  
   Array elements are stored contiguously and indexed directly. Linked-list nodes can be located anywhere in memory and are reached by following pointers.

8. **Why is a linked list suitable for a music playlist?**  
   Songs can be added and removed dynamically without reserving a fixed-size array in advance.

9. **How does insertion work in this program?**  
   It allocates a node, fills it with validated song details, and links it at the end of the list.

10. **How does deletion work?**  
    The program finds the node, changes the link that points to it, and frees its memory.

11. **What is traversal?**  
    Traversal means visiting nodes one by one by following their `next` pointers.

12. **What is a stack?**  
    A stack is a last-in, first-out data structure. The last pointer pushed is the first pointer popped.

13. **How does the stack show the playlist in reverse?**  
    The program pushes pointers from first to last; popping them prints the last song first.

14. **What is time complexity?**  
    It describes how an algorithm's running work grows as the input size grows.

15. **What is the time complexity of searching by song ID?**  
    O(n), because the program may check each node.

16. **What is the time complexity of playing the next song?**  
    O(1), because it follows one `next` pointer or returns to the head.

17. **What is the difference between singly and doubly linked lists?**  
    A singly linked node points only forward. A doubly linked node has both previous and next pointers.

18. **What does `head` represent?**  
    It points to the first node in the playlist, or is `NULL` when the list is empty.

19. **What does `NULL` mean for the last node?**  
    It indicates that there is no next node.

20. **Why does a linked list need extra memory compared with an array?**  
    Each node stores one or more pointers in addition to its data.

21. **What happens when `malloc()` fails?**  
    It returns `NULL`; this program reports the problem and does not add a song.

22. **Why must deleted nodes be freed?**  
    To return their allocated memory and prevent a memory leak.

23. **What is a memory leak?**  
    It occurs when allocated memory is no longer reachable but has not been freed.

24. **Why does adding at the tail take O(n) here?**  
    There is no separate tail pointer, so the program traverses the list to find the final node.

25. **How are song IDs generated?**  
    The program assigns increasing positive integers and does not reuse an ID after deletion.

26. **What is the current-song pointer used for?**  
    It records which node is selected so that statistics and next-song playback can use it.

27. **What happens when Play Next is selected before any song is playing?**  
    The first song becomes the current song.

28. **What happens when Play Next is selected at the last song?**  
    Playback navigation wraps to the first song.

29. **Does reverse display change the playlist order?**  
    No. It uses a temporary stack and leaves every `next` link unchanged.

30. **Why is duration stored as seconds?**  
    It makes adding durations straightforward; the program formats seconds as minutes and seconds for display.

31. **What does `current->next` mean?**  
    It accesses the pointer to the node following the node addressed by `current`.

32. **Why can arrays access an item by index more quickly?**  
    Array elements are contiguous, so an address can be calculated directly from the index. A linked list must be traversed.

33. **What is the purpose of `struct Song *next` inside the structure?**  
    It is a self-referential pointer that stores the address of another `Song` node.

34. **What is the difference between `O(n)` and `O(1)`?**  
    O(n) work grows approximately with the number of items; O(1) work remains constant as the list grows.

35. **How does the program avoid leaving a partially entered song allocated?**  
    If input ends before the new node is linked into the list, the program frees that node.

36. **What happens when the user exits with songs still in the playlist?**  
    The program calls the clear operation, frees every node, and then exits.
