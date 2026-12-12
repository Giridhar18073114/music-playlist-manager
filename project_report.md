# MUSIC PLAYLIST MANAGER

## Experiential Learning Mini Project Report

**Subject:** Data Structures and Applications (DSA)  
**Programme:** Bachelor of Engineering / Bachelor of Technology in Computer Science and Engineering  
**Semester:** Third Semester  
**Project Type:** Experiential Learning Mini Project  
**Team Size:** Four Members  
**Academic Year:** [Insert academic year]  

---

### Submitted by

| No. | Student name | Register / USN number |
|---:|---|---|
| 1 | [Team member 1] | [Register number] |
| 2 | [Team member 2] | [Register number] |
| 3 | [Team member 3] | [Register number] |
| 4 | [Team member 4] | [Register number] |

### Submitted to

**Faculty / Project Guide:** [Insert faculty name]  
**Department:** Computer Science and Engineering  
**Institution:** [Insert institution name]  
**Location:** [Insert city and state]

> Replace bracketed fields with the team's official details before submission.

---

## Certificate

This is to certify that the Experiential Learning mini project titled **“Music Playlist Manager”** is submitted by the four students named above in partial fulfilment of the requirements for the subject **Data Structures and Applications** during the third semester of the Computer Science and Engineering programme.

The project demonstrates the use of a singly linked list and a stack implemented in C, with a web interface connected through Python Flask.

| Project Guide | Head of Department | External Examiner |
|---|---|---|
| Signature: __________ | Signature: __________ | Signature: __________ |
| Name: _______________ | Name: _______________ | Name: _______________ |
| Date: _______________ | Date: _______________ | Date: _______________ |

## Student Declaration

We declare that this report describes the project work completed by our team for the Experiential Learning component of Data Structures and Applications. The implementation uses C for the playlist data structure and operations, and uses Flask and browser technologies to provide the web interface. Sources consulted while preparing the project are listed in the references.

**Team signatures:**  
1. ____________________  2. ____________________  3. ____________________  4. ____________________

## Acknowledgement

We thank our Data Structures and Applications faculty and project guide for their direction and feedback. We also thank our department and institution for providing the opportunity to apply linked-list and stack concepts in a practical project. Finally, we acknowledge the authors and maintainers of the C, Python, Flask, GCC, Git, and web-platform documentation referenced in this report.

---

## Abstract

**Music Playlist Manager** is a responsive web application that demonstrates a practical application of data structures. The playlist itself is implemented in C as a **singly linked list**. Each dynamically allocated song node contains a unique ID, song name, artist, album, duration in seconds, and a pointer to the next node. C functions add, search, update, delete, traverse, play, clear, and calculate statistics for the list. A temporary stack of node pointers produces a reverse-order view without changing the links in the playlist.

The web interface is built with HTML, CSS, and JavaScript. Python Flask validates incoming requests and communicates with one persistent C process through a JSON-lines interface. A separate JSON catalog contains 24 English, Hindi, and Kannada recordings, including source, license, attribution, and direct-audio metadata where verified. Fourteen tracks are enabled for HTML5 playback; ten are marked unavailable because permission or browser playback could not be verified. The browser provides playback and navigation while playlist operations remain in C. A separate C console menu is retained for demonstration.

The project was compiled with GCC and its Flask-to-C integration tests were run. The tests cover the dashboard, catalog, playlist actions, reverse order, validation, and Unicode song details. The browser streams openly licensed Ogg/OGA or WAV recordings directly from Wikimedia Commons for the enabled tracks. Playlist data resides in process memory and is not durable across server restarts.

**Keywords:** Singly linked list, stack, dynamic memory allocation, C, Flask, JSON, web application.

---

## Table of Contents

1. Introduction
2. Problem Definition and Objectives
3. Project Scope and Requirements
4. Technology Stack
5. Data Structures and Design
6. Algorithms
7. System Implementation
8. Testing and Results
9. Complexity Analysis
10. Advantages, Limitations, and Future Work
11. Conclusion
12. References
13. Viva Questions and Answers

---

# 1. Introduction

## 1.1 Background

A playlist is a collection whose contents and order can change as a user adds, removes, or selects songs. A fixed-size array is simple to access by index, but it has a predefined capacity and removal may require shifting later entries. A linked list stores each item in a node connected to the next node. Its nodes can be allocated as required, which makes it a useful structure for demonstrating a changing collection.

This project connects that fundamental DSA idea to a web interface. The browser does not implement a second copy of the playlist. Instead, it sends actions to Flask, which forwards them to the C service. C remains the source of truth for song nodes, IDs, current playback position, and playlist operations.

## 1.2 Project Profile

| Item | Details |
|---|---|
| Project title | Music Playlist Manager |
| Course | Data Structures and Applications |
| Academic level | Third-semester CSE |
| Project category | Experiential Learning Mini Project |
| Team size | Four students |
| Core data structure | Singly linked list implemented in C |
| Additional data structure | Stack of song-node pointers in C |
| Web backend | Python Flask |
| Frontend | HTML5, CSS3, JavaScript |
| Version control | Git and GitHub |
| Hosting target | Render |

## 1.3 Repository and Website

- **GitHub repository:** [music-playlist-manager](https://github.com/Giridhar18073114/music-playlist-manager)
- **Website URL provided by the team:** [Music Playlist Manager on Render](https://music-playlist-manager-ftsa.onrender.com)

The supplied website URL did not return a response during the two availability checks made while preparing this report (both requests timed out). The URL is recorded as provided, but its live availability is **not confirmed here**. This does not change the local build and integration-test results described in Section 8.

## 1.4 Problem Statement

Develop an understandable playlist manager that demonstrates actual linked-list and stack operations in C while providing a responsive web interface. The application must allow songs to be added, displayed, selected, advanced, searched, updated, deleted, reverse-displayed, counted, and cleared. It must validate input and release allocated memory.

## 1.5 Motivation

The project helps students connect abstract DSA operations to visible behavior:

- Insertion creates a node and links it into the list.
- Search and display traverse nodes by following pointers.
- Deletion redirects a link and frees the removed node.
- Play-next follows the current node's `next` pointer.
- A stack provides last-in, first-out ordering for reverse display.

# 2. Problem Definition and Objectives

## 2.1 Objectives

1. Represent songs as nodes in a singly linked list in C.
2. Use `malloc()` and `free()` to manage song-node memory.
3. Automatically assign monotonically increasing song IDs.
4. Implement add, display, play, next, search, update, delete, reverse, statistics, and clear operations.
5. Demonstrate stack-based reverse traversal without reversing or damaging the original list.
6. Connect the C program to Flask using JSON Lines.
7. Provide a clear, responsive interface for desktop and mobile screens.
8. Validate incoming song data and handle empty lists and missing IDs.
9. Keep an additional interactive C console mode for a terminal demonstration.
10. Test the Flask endpoints against the actual compiled C service.

## 2.2 Existing and Proposed Approaches

### Existing approach

A basic fixed-size array playlist can run out of preallocated slots. Removing an entry may require shifting later entries to close a gap. A static paper list does not provide interactive search, update, or playback selection.

### Proposed approach

The proposed application allocates one node for each song and connects the nodes using `next` pointers. Flask forwards browser actions to a long-running C process. The C process carries out the data-structure operations and sends a JSON response back through Flask. A web visualization displays the nodes in their current order.

## 2.3 Scope

The implemented scope includes:

- One in-memory playlist per C service process.
- Song metadata: ID, name, artist, album, and duration.
- A C console interface and a Flask web interface.
- Search by partial song name or artist name, case-insensitive for ordinary ASCII text.
- Previous- and next-song navigation that wraps at both ends of the list.
- A reverse display implemented using a C stack.
- Playlist count, total duration, and current-song reporting.
- A recent-played list maintained temporarily in browser JavaScript memory.
- A separate 24-entry English, Hindi, and Kannada catalog with source and license metadata; 14 entries have browser-confirmed direct audio and 10 are unavailable.
- A native HTML5 audio player for direct audio; the C linked list remains the source of playlist order and navigation.

Full-track streaming, user accounts, playlist persistence, and a database are outside the current implementation.

# 3. Project Scope and Requirements

## 3.1 Functional Requirements

| ID | Requirement | Implemented behavior |
|---|---|---|
| FR-01 | Add song | Accepts song name, artist, album, and positive duration; C allocates a node and assigns an ID. |
| FR-02 | Display playlist | Traverses and returns all songs in insertion order. |
| FR-03 | Play selected song | Selects a song by ID and updates the current-song pointer. |
| FR-04 | Play next song | Follows the next pointer, starts at the head if none is selected, and wraps at the end. |
| FR-05 | Play previous song | Traverses the C list to find the predecessor and wraps to the tail. |
| FR-06 | Search | Finds partial matches in song names or artist names. |
| FR-07 | Delete song | Unlinks the selected ID, adjusts the current pointer if necessary, and frees the node. |
| FR-08 | Update song | Updates metadata while preserving the node's ID and position. |
| FR-09 | Reverse display | Uses a stack of node pointers to return songs in reverse order. |
| FR-10 | Statistics | Counts nodes, sums duration, and returns the current song ID. |
| FR-11 | Clear playlist | Frees every node and resets the current-song pointer. |
| FR-12 | Console mode | Provides an 11-option C terminal menu. |
| FR-13 | Responsive interface | Presents navigation, library, playlist, statistics, DSA visualization, and player controls. |
| FR-14 | Music library | Filters catalog songs by title/artist, language, artist, and genre; displays metadata, attribution, source/license links, and availability. |
| FR-15 | Audio playback | Streams verified direct audio with native play/pause, seek, time, and volume controls; C handles previous/next and the browser advances on `ended`. |

## 3.2 Non-Functional Requirements

- **Clarity:** Functions and user-facing messages are intended to be understandable to a beginner.
- **Input safety:** Web input is validated in Flask and checked again by the C JSON service.
- **Responsiveness:** CSS breakpoints adapt the sidebar and layout for smaller screens.
- **Memory management:** Deleted and cleared song nodes are freed in C.
- **Integration:** Flask serializes access to the shared C process using a thread lock.
- **Portability:** C code uses standard C library facilities and is compiled by GCC.

## 3.3 Hardware Requirements

- Desktop or laptop computer capable of running a C compiler and Python.
- Keyboard, web browser, and terminal.
- Network access when using the hosted website.
- A browser with Ogg/OGA or WAV support and network access to Wikimedia Commons for direct audio playback.

## 3.4 Software Requirements

- GCC or another compatible C99 compiler.
- Python 3.9 or later.
- Flask 3.x.
- Gunicorn on non-Windows production deployments.
- A modern browser supporting JavaScript and the HTML `<dialog>` element.
- Git for source control.

The dependencies are listed in [`requirements.txt`](./requirements.txt). Render deployment instructions are in [`README.md`](./README.md).

# 4. Technology Stack

| Layer | Technologies | Responsibility |
|---|---|---|
| Data structure service | C, GCC | Owns the linked list, stack, ID sequence, and playlist actions. |
| Web backend | Python, Flask | Validates HTTP input and forwards JSON-line commands to C. |
| Frontend markup | HTML5 | Defines navigation, playlist views, forms, dialogs, and controls. |
| Frontend presentation | CSS3 | Provides dark styling, responsive layout, and animations. |
| Frontend behavior | JavaScript | Sends same-origin API requests and renders response data. |
| Inter-process protocol | JSON Lines | Transfers one JSON command/response per line between Flask and C. |
| Version control | Git and GitHub | Stores and tracks the source code. |
| Hosting target | Render | Runs the Flask web service with the compiled C process. |

## 4.1 Why C Implements the Playlist

The academic purpose is to demonstrate DSA, so the linked list is not replaced by a Python list or database table. Flask acts as an integration layer. It does not own playlist state or implement linked-list insertion/deletion; the C process does.

# 5. Data Structures and Design

## 5.1 Singly Linked List

A singly linked list is a sequence of nodes. Each node stores data and a pointer to the next node. The first node is reached through `head`; the final node has `next == NULL`.

```text
head
  |
  v
+-------------------+     +-------------------+     +-------------------+
| Song data         | --> | Song data         | --> | Song data         | --> NULL
| next: address ----|     | next: address ----|     | next: NULL        |
+-------------------+     +-------------------+     +-------------------+
```

In this application, adding a song allocates a node dynamically. Removing a song changes the pointer that links to it and releases its memory. No fixed-size array capacity is declared for the playlist itself; practical capacity remains limited by available memory and the implementation's integer ID/count types.

## 5.2 Song Node Structure

The C source defines:

```c
typedef struct Song {
    int id;
    char name[TEXT_LENGTH];
    char artist[TEXT_LENGTH];
    char album[TEXT_LENGTH];
    int durationSeconds;
    struct Song *next;
} Song;
```

`TEXT_LENGTH` is 100. In the web service, each field is limited to 99 UTF-8 bytes plus the terminating null character. `durationSeconds` must be a positive integer. The C console interface also reads song details into fixed-size character arrays.

## 5.3 Dynamic Memory Management

- `append_song_data()` requests a node with `malloc(sizeof(Song))`.
- A failed allocation returns an error without linking a partial node.
- `unlink_song_by_id()` reconnects the list around a matching node.
- The caller uses `free()` after deleting the detached node.
- `clear_song_nodes()` walks the list, frees each node, and sets the current pointer to `NULL`.
- At the end of the JSON service, remaining song nodes are cleared before C exits.

## 5.4 Stack for Reverse Display

The reverse-display function first counts the nodes, allocates a temporary array of pointers, and pushes each node pointer as it traverses from head to tail. It then pops the pointers and serializes the song data in last-in, first-out order. This adds O(n) temporary pointer storage while leaving the linked-list links unchanged.

The stack is dynamically allocated and freed within the reverse operation. If allocation fails, the operation returns an error rather than reversing or partially modifying the playlist.

## 5.5 Current Song and ID Management

- `currentSong` points to the song selected by the user or by Play Next.
- Playing the next song moves to `currentSong->next`; when there is no current song or the current node is last, it selects `head`.
- If the current song is deleted, the pointer moves to the deleted node's successor, or to the new head if there is no successor.
- IDs begin at 1 and increase. Deleting or clearing songs does not reuse prior IDs. The service refuses further additions after exhausting the positive `int` range.

## 5.6 System Architecture

```text
┌───────────────────────────────────────────────┐
│ Browser                                       │
│ HTML + CSS + JavaScript                       │
└──────────────────────┬────────────────────────┘
                       │ HTTP JSON
                       v
┌───────────────────────────────────────────────┐
│ Python Flask                                  │
│ Routes, validation, thread-safe process access│
└──────────────────────┬────────────────────────┘
                       │ JSON Lines on stdin/stdout
                       v
┌───────────────────────────────────────────────┐
│ Persistent C service (main.c --json)          │
│ Singly linked list + temporary reverse stack  │
└───────────────────────────────────────────────┘
```

One C service process is started when the Flask application is created. A Python lock serializes requests so that two web threads do not interleave commands on the process's standard input and output.

## 5.7 Request and Response Flow

1. A user selects a control or submits a form in the browser.
2. JavaScript sends a same-origin HTTP request to Flask.
3. Flask validates the action and fields.
4. Flask encodes one JSON object and writes it as a line to the C service.
5. C performs the requested operation on the linked list.
6. C returns one JSON response line containing the current playlist, statistics, and operation-specific data.
7. Flask returns that response to JavaScript.
8. JavaScript updates the view using DOM text nodes.

The response includes the complete song list after an operation, so response generation and transfer grow with playlist size.

## 5.8 Flask API

| HTTP route | Request | Purpose |
|---|---|---|
| `GET /` | None | Serves the dashboard. |
| `GET /api/state` | None | Requests the current state from C. |
| `POST /api/action` | JSON object with an `action` | Validates and forwards a playlist command. |

Supported `action` values are:

| Action | Required JSON fields |
|---|---|
| `add` | `name`, `artist`, `album`, `duration_seconds` |
| `play` | `id` |
| `next` | None |
| `search` | `query` |
| `delete` | `id` |
| `update` | `id`, `name`, `artist`, `album`, `duration_seconds` |
| `reverse` | None |
| `clear` | None |

Example request:

```json
{
  "action": "add",
  "name": "Midnight City",
  "artist": "M83",
  "album": "Hurry Up, We're Dreaming",
  "duration_seconds": 241
}
```

Example response shape:

```json
{
  "ok": true,
  "message": "Added song with ID 1.",
  "songs": [
    {
      "id": 1,
      "name": "Midnight City",
      "artist": "M83",
      "album": "Hurry Up, We're Dreaming",
      "duration_seconds": 241
    }
  ],
  "current_song_id": null,
  "statistics": {
    "count": 1,
    "duration_seconds": 241
  }
}
```

The `reverse` response additionally includes `reverse_songs`; a `search` response includes `matches`.

## 5.9 Frontend Design

The interface uses a dark dashboard with green accents, rounded cards, hover feedback, a dedicated Music Library, and a fixed responsive player. The library filters 24 entries by title/artist, language, artist, and genre, and shows duration, source/license, attribution, and availability. Since Commons did not provide reusable album artwork for the selected recordings, cards display original CSS music-note placeholders rather than third-party cover art.

The frontend includes:

- Add and edit forms with duration specified in seconds.
- Track rows with play, edit, and delete controls.
- Search results from the C service.
- The native HTML5 `<audio controls>` player supplies play/pause, seeking, elapsed/total time, and volume; separate buttons request previous/next from C.
- C-backed playlist selection and previous/next navigation; the browser audio element plays the selected direct audio file and requests the next C song on `ended`.
- Per-track source, license, attribution, and unavailable-source messages; no playback URL is exposed for entries that failed verification.
- Count, total duration, current track, and a browser-computed artist summary.
- An interactive visualization of C-provided nodes and `next` links.
- A reverse-order view showing stack pop order.
- Responsive navigation/layout and reduced-motion CSS support.

Recently Played is maintained by JavaScript in page memory. It is not stored in a database or browser storage and is cleared by a page reload.

The catalog uses Wikimedia Commons file pages because they publish source, author, license, and direct upload details. The metadata is bundled in JSON; Flask validates it and the browser streams audio directly from Commons without a proxy or metadata API. Internet Archive search results were not treated as permission because item-level licensing could not be established consistently. Jamendo was not integrated because its API requires a registered application credential and is unnecessary for this static catalog. Direct audio and reuse permissions were reviewed separately; where browser playback was not confirmed, the UI disables playback even when a license page exists.

## 5.10 Flowchart

```mermaid
flowchart TD
    A([User interacts with browser]) --> B[JavaScript sends HTTP JSON]
    B --> C[Flask validates request]
    C --> D{Valid request?}
    D -- No --> E[Return JSON error]
    E --> A
    D -- Yes --> F[Send JSON line to C service]
    F --> G{Requested operation}
    G --> H[Traverse or modify linked list]
    G --> I[Push and pop node pointers for reverse]
    G --> J[Play / next / statistics / clear]
    H --> K[Create JSON response]
    I --> K
    J --> K
    K --> L[Flask returns response]
    L --> M[JavaScript updates the page]
```

# 6. Algorithms

## 6.1 Add Song

1. Validate the text fields and positive duration.
2. Check that the ID sequence has not been exhausted.
3. Allocate a `Song` node using `malloc()`.
4. Copy the validated metadata into the node.
5. Assign the next ID and set `next` to `NULL`.
6. Traverse from `head` to the final node.
7. Link the final node to the new node; if the list was empty, set `head`.
8. Advance the ID sequence and return the updated state.

## 6.2 Display Playlist

1. Set a pointer to `head`.
2. While the pointer is not `NULL`, output the current song.
3. Move the pointer to `current->next`.
4. Stop at `NULL`; report the song count.

The web version serializes the linked list into the JSON `songs` array. The C console version prints the details directly.

## 6.3 Play Song by ID

1. Start at `head`.
2. Compare each node's ID with the requested ID.
3. If an ID matches, set `currentSong` to that node and return it.
4. If traversal reaches `NULL`, report that the song was not found.

## 6.4 Play Next Song

1. If the list is empty, report that there is nothing to play.
2. If no current song is selected, set `currentSong = head`.
3. Else if `currentSong->next` exists, move to that node.
4. Otherwise, wrap to `head`.
5. Return the selected song.

## 6.5 Search

1. Validate a non-empty query.
2. Traverse the list from `head`.
3. Check each song name and artist for the query.
4. Add each match to the results.
5. Return the matches; if none match, return an empty results array.

Search is partial and case-insensitive for the C locale's character handling. It checks song name and artist, not album.

## 6.6 Delete Song

1. Start from the link that points to `head`.
2. Follow links until the target ID is found or the list ends.
3. If no target is found, return a not-found message.
4. Change the link that points to the target so it points to `target->next`.
5. If the current-song pointer refers to the target, move it to the successor or new head.
6. Free the detached node.

The pointer-to-pointer technique lets the same unlink operation remove the head node or a later node.

## 6.7 Update Song

1. Find the node by ID.
2. Validate all replacement details.
3. Copy the new name, artist, album, and duration to that node.
4. Keep its song ID, list position, and pointer unchanged.

## 6.8 Reverse Display Using a Stack

1. Count the nodes in the list.
2. Allocate a stack array with capacity for that many node pointers.
3. Traverse from `head` to `NULL`, pushing each node pointer.
4. Pop and serialize each node until the stack is empty.
5. Free the temporary stack array.

## 6.9 Playlist Statistics

1. Traverse all nodes.
2. Increment a counter and add each duration to a `long long` total.
3. Return the count, duration in seconds, and current-song ID.
4. The frontend formats the duration as `MM:SS` or `H:MM:SS`.

## 6.10 Clear Playlist

1. While `head` is not `NULL`, store the head node in a temporary pointer.
2. Advance `head` to its `next`.
3. Free the temporary node.
4. Set `currentSong` to `NULL`.
5. Return the number of removed nodes.

## 6.11 Console Exit

The C console menu calls the clear operation before exiting. If input reaches end-of-file, it also clears the list before returning.

# 7. System Implementation

## 7.1 Project File Organization

```text
music_playlist_manager/
├── main.c
├── app.py
├── requirements.txt
├── README.md
├── project_report.md
├── sample_output.txt
├── .gitignore
├── templates/
│   └── index.html
├── static/
│   ├── css/
│   │   └── style.css
│   └── js/
│       └── app.js
└── tests/
    ├── __init__.py
    └── test_web_app.py
```

## 7.2 C Source (`main.c`)

The C source has two modes:

- **Console mode:** Running the executable without arguments shows the 11-option interactive menu.
- **JSON service mode:** Running it with `--json` reads JSON requests one line at a time and emits JSON responses one line at a time.

The C source defines the `Song` structure and shared helpers for appending, finding, unlinking, updating, and freeing nodes. It contains the linked-list operations, statistics traversal, case-insensitive search, JSON parsing/serialization, and stack-based reverse output.

The service process initializes an empty list on startup and clears allocated nodes when standard input closes. It does not read or write a playlist file.

## 7.3 Flask Backend (`app.py`)

`CPlaylistService` builds the C executable if it is missing or older than `main.c`, then starts it with `--json`. Flask routes serve the dashboard, return playlist state, and validate/forward actions. A lock ensures one request/response exchange at a time. Flask returns an error status for invalid input or a C service failure.

The module exposes `app` for a WSGI server such as Gunicorn. The development entry point binds to `0.0.0.0` and uses the `PORT` environment variable when provided.

## 7.4 HTML, CSS, and JavaScript

- `templates/index.html` defines the navigation and page sections.
- `static/css/style.css` provides the visual design, responsive layout, animation, and reduced-motion handling.
- `static/js/app.js` requests state/actions from the same-origin `/api/state` and `/api/action` routes, then updates the page.

Song text is inserted into the page using DOM text properties rather than interpreted as markup.

## 7.5 Input Validation

Web requests are restricted to JSON objects and known actions. Flask checks that text fields are non-empty, within the 99-byte UTF-8 limit, and do not contain control characters. Song IDs and durations must be positive integers within the C `int` range; JSON booleans are not accepted as integers. The C JSON service also validates fields and request sizes. The body size is capped by Flask.

The console mode separately checks menu choices, numeric inputs, empty text, and field lengths.

## 7.6 GitHub and Render

Git is used for source control. The repository URL is provided in Section 1.3. Render is the specified hosting target and the README contains the build and start commands.

The current data design is in-memory. A Render service restart, deploy, worker replacement, or scaling to multiple workers can clear or split playlist state. The recommended deployment uses one Gunicorn worker; durable multi-user operation would require persistence and user/session isolation.

# 8. Testing and Results

## 8.1 Test Environment

| Component | Verification environment |
|---|---|
| Operating system | Windows |
| C compiler | GCC 6.3.0 (MinGW) |
| C compile flags | `-std=c99 -O2 -Wall -Wextra -Wpedantic -Wconversion -Wshadow` |
| Python | Python 3.14 |
| Web framework | Flask 3.1 |
| Test runner | Python `unittest` |

## 8.2 Automated Integration Tests

The suite in `tests/test_web_app.py` runs the real C service through Flask's test client. The following six tests passed on **12 December 2026**:

| Test | Verified behavior | Result |
|---|---|---|
| `test_dashboard_and_state_route` | Dashboard route, empty playlist, statistics, and 24-song catalog with 14 available / 10 unavailable entries | PASS |
| `test_linked_list_operations_and_stack_reverse` | Add, search, C stack reverse, play, next/previous wrap, delete, update, and clear | PASS |
| `test_library_sources_and_previous_on_empty_playlist` | HTTPS host/license schema, unavailable URL handling, and empty-list previous navigation | PASS |
| `test_every_library_song_can_be_added_to_the_c_list` | All 24 catalog records pass Flask validation and become C linked-list nodes | PASS |
| `test_validation_and_missing_song_errors` | Empty/invalid fields, overlong name, missing ID, and unknown action | PASS |
| `test_utf8_song_details_round_trip` | Unicode song name passes through Flask and the C service | PASS |

Command run from the project directory:

```powershell
py -3.14 -m unittest discover -s tests -t . -v
```

**Observed result:** `Ran 6 tests ... OK`.

## 8.3 Manual Browser and Media Verification

The local application was opened in the integrated Chromium browser. These checks are manual browser observations, not Python unit tests:

| Check | Result |
|---|---|
| Direct audio loading and playback | Confirmed for 14 catalog tracks; only those remain marked available. |
| Native audio controls | `<audio controls>` was present; play/pause, seeking, elapsed/total time, and volume were exercised. |
| C-backed next and previous | Passed with two catalog tracks in the C playlist. |
| Advance when audio ends | Passed: ending “Be Thankful Song” advanced the C current ID and began “Scarborough Fair.” |
| Search/language/genre filters | Search returned one matching track; Kannada filter returned eight entries; the “Not verified” genre filter returned seven. |
| Mobile layout | At a 375 CSS-pixel viewport, document/body width remained 375 pixels with no horizontal scrolling. |
| Unavailable records | State Song of Montana failed to load; Don't You Know loaded metadata but did not advance playback. Both are disabled. |

Two representative Wikimedia requests returned HTTP 206 with byte-range support. An earlier parallel probe was rate-limited by Wikimedia; audio was subsequently checked through the browser one file at a time. External availability can still change after these checks.

## 8.4 C Compilation and JSON-Service Check

The following GCC compilation succeeded:

```sh
gcc -std=c99 -O2 -Wall -Wextra -Wpedantic -Wconversion -Wshadow main.c -o playlist_service
```

A JSON-lines smoke check added a song and requested a reverse view in the same running C process. The response contained song ID 1 and the expected `reverse_songs` entry.

## 8.5 Functional Test Cases

The expected results below describe the program's operation. Rows marked automated are covered by the integration suite; this is not a claim that every row has a separate unit-test function.

| No. | Test case | Expected result | Evidence |
|---:|---|---|---|
| 1 | Add several songs | Songs are appended and receive consecutive increasing IDs. | Automated C/Flask test |
| 2 | Request state for an empty list | `songs` is empty and count/duration are zero. | Automated |
| 3 | Play a selected ID | Current-song ID changes to that song. | Automated |
| 4 | Play next | Moves to successor; wraps from last song to head. | Automated |
| 5 | Search by artist | Matching song objects are returned. | Automated |
| 6 | Search term has no match | Search response has no matching songs. | Behavior implemented; no separate assertion in current suite |
| 7 | Delete existing ID | Song is removed and memory freed. | Automated |
| 8 | Delete nonexistent ID | Returns a not-found error; list remains unchanged. | Related missing-ID validation tested for play; delete not separately asserted |
| 9 | Update existing ID | Metadata changes while ID stays the same. | Automated |
| 10 | Reverse a multi-song list | Reverse response is last-to-first; original `songs` order is unchanged. | Automated |
| 11 | Clear list | Song count becomes zero and current ID becomes null. | Automated |
| 12 | Submit an unknown action or invalid fields | HTTP 400 response with a validation message. | Automated |
| 13 | Add Unicode metadata | Song text is returned correctly through JSON. | Automated |
| 14 | Exit console with songs | Allocated nodes are released. | Implemented; not separately covered by current Flask tests |

## 8.6 Sample Console Output

A captured console-mode demonstration is stored in [`sample_output.txt`](./sample_output.txt). It adds two songs, displays them, plays the first song, advances to the second song, displays the reverse order, and reports total duration.

```text
Total songs: 2
Total playlist duration: 06:55
Currently playing: Save Your Tears - The Weeknd (ID 2)
Playlist memory released. Goodbye!
```

The example total is `200 + 215 = 415` seconds, which is `6 minutes 55 seconds`.

## 8.7 Deployment Verification Status

The Render URL was supplied by the team. HTTP requests to the home page and state endpoint timed out during report preparation, so live availability was not verified. Local C compilation and the Flask-to-C integration tests passed. A live Render response should be checked again before final external demonstration.

# 9. Complexity Analysis

Let `n` be the number of song nodes. The metadata fields have fixed maximum length, so comparing one field is bounded by that limit.

| Operation | Time | Extra space | Reason |
|---|---:|---:|---|
| Append song | O(n) | O(1), excluding the new node | Traverses from head to the end because no tail pointer is stored. |
| Display all songs | O(n) | O(1) for console; O(n) response data for web | Visits/serializes each node. |
| Find or play by ID | O(n) | O(1) | The node may be anywhere in the singly linked list. |
| Play next | O(1) | O(1) | Follows one pointer or selects head. |
| Search by name/artist | O(n) | O(k) results, up to O(n) | Checks each node; `k` is the number of matches. |
| Delete by ID | O(n) | O(1) | Traversal locates the node; pointer update and free are O(1). |
| Update by ID | O(n) | O(1) | Traverses to find the node, then replaces fixed-size fields. |
| Reverse display | O(n) | O(n) | Pushes one node pointer per song, then pops each pointer. |
| Statistics | O(n) | O(1) in C | Traverses to count and sum durations. |
| Clear playlist | O(n) | O(1) | Frees each node once. |

The linked-list storage is O(n) nodes. The web service returns a complete playlist snapshot after each operation, which adds O(n) serialization and transfer work. Reverse display additionally uses O(n) stack storage.

# 10. Advantages, Limitations, and Future Work

## 10.1 Advantages

- Demonstrates real linked-list operations in C rather than simulating them only in the browser.
- Allocates nodes dynamically as songs are added.
- Deletion avoids shifting later items as an array would.
- Displays pointer structure and stack reverse order in the web interface.
- Shares one core C implementation between the console and web modes.
- Separates browser presentation, Flask HTTP handling, and C data-structure work.
- Validates request fields and handles allocation failures and missing songs.
- Includes automated integration tests for important operations.

## 10.2 Limitations

1. Ten catalog entries are unavailable: seven commercial Kannada songs and one commercial English song lack a verified free audio license; two licensed Commons recordings did not pass the browser playback check.
2. The fourteen playable files are hosted externally and can become unavailable or rate-limited. Browser codec support varies; Ogg support is not consistent in Safari.
3. Commons pages do not provide reusable album-cover art for the selected recordings, so the interface uses original placeholders.
4. CC BY and CC BY-SA tracks require attribution; CC BY-SA applies share-alike terms to adaptations. Users should follow each linked license and source page.
5. Playlist data exists only in C process memory and is lost on restart or deployment.
6. The web application has one shared playlist and no authentication or per-user data isolation.
7. Multiple Gunicorn workers or instances would have separate in-memory lists.
8. Searching and selecting by ID require traversal from the head.
9. Appending takes O(n) because the list does not maintain a tail pointer.
10. Recently played history exists only in JavaScript page memory and resets on page reload.
11. Song text fields are limited to 99 UTF-8 bytes.
12. A custom small JSON parser is used in the C service, rather than a full JSON library.
13. The live Render URL did not respond during the checks for this report.

## 10.3 Future Enhancements

- Add persistent storage and load/save operations while keeping linked-list operations in C.
- Add user accounts and isolate each user's playlist.
- Add more verified, openly licensed recordings where the source and playback can be independently checked.
- Re-test unavailable Commons files if their delivery or browser compatibility changes.
- Maintain a tail pointer to make append O(1).
- Support sorting by song name, artist, or duration.
- Add more stress, malformed-JSON, console, and memory-safety tests.
- Move to a standards-compliant C JSON parser if the protocol becomes more complex.
- Add deployment health checks and verify the Render service after each deployment.
- Allow the user to edit individual fields or undo playlist changes.

## 10.4 Suggested Team Work Allocation

The following is a suggested division for a four-person presentation. It is not a claim about the team's actual contributions; revise it to match the work each member performed.

| Member | Suggested presentation area |
|---|---|
| Member 1 | Problem statement, objectives, and linked-list node design |
| Member 2 | C insertion, search, play-next, update, and delete operations |
| Member 3 | Stack reverse, statistics, memory management, and test cases |
| Member 4 | Flask/API integration, frontend, Git workflow, and deployment |

# 11. Conclusion

Music Playlist Manager demonstrates the use of a singly linked list and stack in an application that students can interact with through both a terminal and a browser. C owns the playlist nodes and performs its core operations. Flask provides the HTTP interface and communicates with the C process through JSON Lines, while the frontend renders the resulting data and visualizes the structure.

The implementation was compiled with GCC and six Flask-to-C integration tests passed. The 24-entry catalog has 14 browser-verified, direct-play recordings under open licenses and ten explicitly unavailable entries. Source and license links provide attribution; unavailable recordings receive no playback URL. The native audio element streams from Wikimedia Commons, while C continues to own playlist operations, previous/next navigation, and stack-based reverse traversal. Important limitations include external media availability, incomplete Kannada open-audio supply, no cover artwork, no authentication, and no durable playlist storage. The supplied public site was not reachable during earlier report preparation.

# 12. References

1. Brian W. Kernighan and Dennis M. Ritchie, *The C Programming Language*, 2nd edition, Prentice Hall.
2. Ellis Horowitz, Sartaj Sahni, and Susan Anderson-Freed, *Fundamentals of Data Structures in C*.
3. ISO/IEC 9899, *Programming Languages — C*.
4. Python Software Foundation, *Python 3 Documentation*, <https://docs.python.org/3/>.
5. Pallets Projects, *Flask Documentation*, <https://flask.palletsprojects.com/>.
6. GNU Project, *GCC Documentation*, <https://gcc.gnu.org/onlinedocs/>.
7. Render, *Web Services Documentation*, <https://render.com/docs/web-services>.
8. MDN Web Docs, *HTML, CSS, and JavaScript References*, <https://developer.mozilla.org/>.
9. Wikimedia Commons, *Reusing content outside Wikimedia*, <https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia>.
10. Creative Commons, *Attribution 3.0 Unported*, <https://creativecommons.org/licenses/by/3.0/>.
11. Creative Commons, *Attribution-ShareAlike 3.0 Unported*, <https://creativecommons.org/licenses/by-sa/3.0/>.
12. Creative Commons, *Attribution-ShareAlike 4.0 International*, <https://creativecommons.org/licenses/by-sa/4.0/>.
13. Project source repository, <https://github.com/Giridhar18073114/music-playlist-manager>.

# 13. Viva Questions and Answers

### Data Structures and Linked Lists

1. **What is a data structure?**  
   A data structure organizes data so that a program can access and modify it.

2. **What is a linked list?**  
   It is a sequence of nodes connected by pointers.

3. **What is a node?**  
   A node stores data and one or more links to other nodes.

4. **What is a singly linked list?**  
   A linked list where every node points to the next node only.

5. **What is the `head` pointer?**  
   It points to the first node, or is `NULL` when the list is empty.

6. **What does `NULL` indicate in the final node?**  
   There is no node after it.

7. **What does `struct Song *next` represent?**  
   It stores the address of the next `Song` node.

8. **What is traversal?**  
   Visiting nodes in sequence by following their links.

9. **How does this project append a song?**  
   It allocates a node and traverses to the final link before attaching it.

10. **Why does append take O(n) in this implementation?**  
    The list does not keep a tail pointer, so it searches from the head to the end.

11. **How does deletion work?**  
    The program finds the link to the node, bypasses the node, and frees it.

12. **What is a pointer-to-pointer used for during deletion?**  
    It lets the unlink function update the head link or a later node's `next` link through the same approach.

13. **What is the difference between singly and doubly linked lists?**  
    A singly linked list points forward only. A doubly linked list has both previous and next pointers.

14. **What is one disadvantage of a linked list compared with an array?**  
    Direct indexing is unavailable; reaching an item requires traversal.

15. **Why is a linked list appropriate for a changing playlist?**  
    Nodes can be allocated and removed as needed without a fixed playlist array capacity.

### Dynamic Memory and Stack

16. **What is dynamic memory allocation?**  
    Requesting memory while a program runs and releasing it when it is no longer needed.

17. **What does `malloc()` do?**  
    It requests a block of memory and returns its address, or `NULL` if allocation fails.

18. **What does `free()` do?**  
    It releases memory previously allocated dynamically.

19. **What is a memory leak?**  
    Allocated memory that is no longer needed but has not been released.

20. **How does this project prevent song-node leaks on clear?**  
    It repeatedly saves the head node, advances the head, and frees the saved node.

21. **What is a stack?**  
    A last-in, first-out data structure.

22. **How does the stack display the list in reverse?**  
    Node pointers are pushed from head to tail and popped from tail to head.

23. **Does reverse display change the linked list?**  
    No. It changes only the temporary stack position, not any `next` pointer.

24. **What is the extra space required for reverse display?**  
    O(n), for one pointer per song node.

### Operations and Complexity

25. **What is time complexity?**  
    It describes how an algorithm's running work changes as the input size grows.

26. **What is the time complexity of searching for an ID?**  
    O(n), because the program may visit every node.

27. **What is the time complexity of Play Next?**  
    O(1), because it follows one `next` link or returns to `head`.

28. **What is the time complexity of displaying all songs?**  
    O(n), as every node is visited or serialized.

29. **What is the time complexity of clearing the list?**  
    O(n), because each node is freed once.

30. **How are song IDs assigned?**  
    The C service assigns increasing positive integers starting at 1.

31. **Are deleted IDs reused?**  
    No. IDs continue increasing during the lifetime of the C process.

32. **What happens when Play Next is selected before a song is chosen?**  
    The first node becomes the current song.

33. **What happens when Play Next is selected at the last node?**  
    The current pointer wraps to the head node.

34. **How does search match a query?**  
    C checks whether it appears in the song name or artist name; partial matches are accepted.

### Full-Stack Integration

35. **What is Flask responsible for in this application?**  
    It serves the page, validates HTTP input, and forwards JSON commands to the C process.

36. **Where does the actual playlist data live?**  
    In dynamically allocated `Song` nodes owned by the C service process.

37. **How does Flask communicate with C?**  
    It sends and receives one JSON object per line through the C process's standard input and output.

38. **Why is the C service kept running?**  
    So the linked list remains available between HTTP requests handled by that process.

39. **What is JSON Lines?**  
    A format where each line is a separate JSON value, useful for simple request-response streams.

40. **Does the application use a database?**  
    No. The current playlist is in memory and is lost when the C process stops.

41. **Does the Play button stream audio?**  
    No. It selects a song and simulates playlist navigation.

42. **Why is one Gunicorn worker recommended?**  
    Each worker would otherwise have its own independent in-memory C playlist.

43. **What do the HTML, CSS, and JavaScript parts do?**  
    HTML structures the interface, CSS styles it, and JavaScript sends requests and renders responses.

44. **How does the web interface avoid interpreting song names as HTML?**  
    It uses DOM text properties such as `textContent` for displayed song values.

45. **What test checks that Flask and C work together?**  
    `tests/test_web_app.py` uses Flask's test client and communicates with a compiled C service.

