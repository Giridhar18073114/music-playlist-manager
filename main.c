#include <ctype.h>
#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define TEXT_LENGTH 100
#define INPUT_LENGTH 256

typedef struct Song {
    int id;
    char name[TEXT_LENGTH];
    char artist[TEXT_LENGTH];
    char album[TEXT_LENGTH];
    int durationSeconds;
    struct Song *next;
} Song;

static void print_header(const char *title);
static int read_line(const char *prompt, char *buffer, size_t bufferSize);
static int read_integer(const char *prompt, long minimum, long maximum, int *value);
static int read_text(const char *prompt, char *text, size_t textSize);
static char *trim_whitespace(char *text);
static void print_duration(long long totalSeconds);
static void print_song(const Song *song);
static int count_songs(const Song *head);
static int run_console(void);
static int run_json_service(void);
static int append_song_data(Song **head, int *nextSongId, int *idExhausted,
                            const char *name, const char *artist, const char *album,
                            int durationSeconds, int *assignedId);
static int restore_song_data(Song **head, int *nextSongId, int *idExhausted,
                             int id, const char *name, const char *artist,
                             const char *album, int durationSeconds);
static Song *find_song_by_id(Song *head, int id);
static Song *unlink_song_by_id(Song **head, int id);
static void update_song_data(Song *song, const char *name, const char *artist,
                             const char *album, int durationSeconds);
static int clear_song_nodes(Song **head, Song **currentSong);
static void add_song(Song **head, int *nextSongId, int *idExhausted);
static void display_playlist(const Song *head);
static void play_song(Song *head, Song **currentSong);
static void play_next_song(Song *head, Song **currentSong);
static void play_previous_song(Song *head, Song **currentSong);
static void search_songs(const Song *head);
static void delete_song(Song **head, Song **currentSong);
static void update_song(Song *head);
static void display_reverse(const Song *head);
static void display_statistics(const Song *head, const Song *currentSong);
static int clear_playlist(Song **head, Song **currentSong);
static int contains_case_insensitive(const char *text, const char *query);

int main(int argc, char *argv[])
{
    if (argc == 2 && strcmp(argv[1], "--json") == 0) {
        return run_json_service();
    }
    if (argc != 1) {
        fprintf(stderr, "Usage: %s [--json]\n", argv[0]);
        return 2;
    }
    return run_console();
}

static int run_console(void)
{
    Song *head = NULL;
    Song *currentSong = NULL;
    int nextSongId = 1;
    int idExhausted = 0;
    int choice;

    for (;;) {
        print_header("MUSIC PLAYLIST MANAGER");
        printf("  1. Add Song\n");
        printf("  2. Display Playlist\n");
        printf("  3. Play Song\n");
        printf("  4. Play Next Song\n");
        printf("  5. Search Song\n");
        printf("  6. Delete Song\n");
        printf("  7. Update Song\n");
        printf("  8. Display Playlist in Reverse\n");
        printf("  9. Playlist Statistics\n");
        printf(" 10. Clear Playlist\n");
        printf(" 11. Exit\n");
        printf("------------------------------------------------------------\n");

        if (!read_integer("Enter your choice: ", 1, 11, &choice)) {
            break;
        }

        switch (choice) {
        case 1:
            add_song(&head, &nextSongId, &idExhausted);
            break;
        case 2:
            display_playlist(head);
            break;
        case 3:
            play_song(head, &currentSong);
            break;
        case 4:
            play_next_song(head, &currentSong);
            break;
        case 5:
            search_songs(head);
            break;
        case 6:
            delete_song(&head, &currentSong);
            break;
        case 7:
            update_song(head);
            break;
        case 8:
            display_reverse(head);
            break;
        case 9:
            display_statistics(head, currentSong);
            break;
        case 10:
            clear_playlist(&head, &currentSong);
            break;
        case 11:
            clear_playlist(&head, &currentSong);
            printf("\nPlaylist memory released. Goodbye!\n");
            return 0;
        default:
            /* read_integer validates the menu range before this point. */
            break;
        }

        printf("\nPress Enter to return to the menu...");
        {
            char pauseBuffer[INPUT_LENGTH];
            if (!read_line("", pauseBuffer, sizeof(pauseBuffer))) {
                break;
            }
        }
    }

    clear_playlist(&head, &currentSong);
    printf("\nInput ended. Playlist memory released. Goodbye!\n");
    return 0;
}

static void print_header(const char *title)
{
    printf("\n============================================================\n");
    printf("  %s\n", title);
    printf("============================================================\n");
}

/* Returns 1 for a line, 0 for EOF, and -1 when the line is too long. */
static int read_line(const char *prompt, char *buffer, size_t bufferSize)
{
    size_t length;
    int character;

    printf("%s", prompt);
    if (fgets(buffer, (int)bufferSize, stdin) == NULL) {
        return 0;
    }

    length = strlen(buffer);
    if (length > 0 && buffer[length - 1] == '\n') {
        buffer[length - 1] = '\0';
    } else if (!feof(stdin)) {
        while ((character = getchar()) != '\n' && character != EOF) {
            /* Discard the remainder of an overlong input line. */
        }
        printf("Input is too long. Please try again.\n");
        return -1;
    }

    if (length > 1 && buffer[length - 2] == '\r') {
        buffer[length - 2] = '\0';
    }
    return 1;
}

static int read_integer(const char *prompt, long minimum, long maximum, int *value)
{
    char input[INPUT_LENGTH];

    for (;;) {
        char *end;
        long parsedValue;
        int status = read_line(prompt, input, sizeof(input));

        if (status == 0) {
            return 0;
        }
        if (status == -1) {
            continue;
        }

        errno = 0;
        parsedValue = strtol(input, &end, 10);
        while (isspace((unsigned char)*end)) {
            ++end;
        }
        if (input == end || *end != '\0' || errno == ERANGE ||
            parsedValue < minimum || parsedValue > maximum) {
            printf("Please enter a whole number from %ld to %ld.\n", minimum, maximum);
            continue;
        }

        *value = (int)parsedValue;
        return 1;
    }
}

static char *trim_whitespace(char *text)
{
    char *start = text;
    char *end;

    while (isspace((unsigned char)*start)) {
        ++start;
    }
    end = start + strlen(start);
    while (end > start && isspace((unsigned char)end[-1])) {
        --end;
    }
    *end = '\0';
    if (start != text) {
        memmove(text, start, (size_t)(end - start) + 1);
    }
    return text;
}

static int read_text(const char *prompt, char *text, size_t textSize)
{
    char input[INPUT_LENGTH];

    for (;;) {
        int status = read_line(prompt, input, sizeof(input));

        if (status == 0) {
            return 0;
        }
        if (status == -1) {
            continue;
        }

        trim_whitespace(input);
        if (input[0] == '\0') {
            printf("This field cannot be empty.\n");
            continue;
        }
        if (strlen(input) >= textSize) {
            printf("Please enter no more than %u characters.\n",
                   (unsigned int)(textSize - 1));
            continue;
        }

        strcpy(text, input);
        return 1;
    }
}

static void print_duration(long long totalSeconds)
{
    long long hours = totalSeconds / 3600;
    long long minutes = (totalSeconds % 3600) / 60;
    long long seconds = totalSeconds % 60;

    if (hours > 0) {
        printf("%lld:%02lld:%02lld", hours, minutes, seconds);
    } else {
        printf("%02lld:%02lld", minutes, seconds);
    }
}

static void print_song(const Song *song)
{
    printf("  ID: %d | Song: %s | Artist: %s | Album: %s | Duration: ",
           song->id, song->name, song->artist, song->album);
    print_duration(song->durationSeconds);
    printf("\n");
}

static int count_songs(const Song *head)
{
    int count = 0;
    const Song *current = head;

    while (current != NULL) {
        ++count;
        current = current->next;
    }
    return count;
}

static int append_song_data(Song **head, int *nextSongId, int *idExhausted,
                            const char *name, const char *artist, const char *album,
                            int durationSeconds, int *assignedId)
{
    Song *newSong;
    Song **tail;

    if (*idExhausted) {
        return 0;
    }

    newSong = (Song *)malloc(sizeof(Song));
    if (newSong == NULL) {
        return -1;
    }

    newSong->id = *nextSongId;
    strcpy(newSong->name, name);
    strcpy(newSong->artist, artist);
    strcpy(newSong->album, album);
    newSong->durationSeconds = durationSeconds;
    newSong->next = NULL;

    tail = head;
    while (*tail != NULL) {
        tail = &(*tail)->next;
    }
    *tail = newSong;

    if (*nextSongId == INT_MAX) {
        *idExhausted = 1;
    } else {
        ++(*nextSongId);
    }
    *assignedId = newSong->id;
    return 1;
}

static int restore_song_data(Song **head, int *nextSongId, int *idExhausted,
                             int id, const char *name, const char *artist,
                             const char *album, int durationSeconds)
{
    Song *newSong;
    Song **tail;

    if (id < 1 || find_song_by_id(*head, id) != NULL) {
        return 0;
    }

    newSong = (Song *)malloc(sizeof(Song));
    if (newSong == NULL) {
        return -1;
    }

    newSong->id = id;
    strcpy(newSong->name, name);
    strcpy(newSong->artist, artist);
    strcpy(newSong->album, album);
    newSong->durationSeconds = durationSeconds;
    newSong->next = NULL;

    tail = head;
    while (*tail != NULL) {
        tail = &(*tail)->next;
    }
    *tail = newSong;

    if (id >= *nextSongId) {
        if (id == INT_MAX) {
            *idExhausted = 1;
        } else {
            *nextSongId = id + 1;
        }
    }
    return 1;
}

static Song *find_song_by_id(Song *head, int id)
{
    while (head != NULL && head->id != id) {
        head = head->next;
    }
    return head;
}

static Song *unlink_song_by_id(Song **head, int id)
{
    Song **link = head;
    Song *song;

    while (*link != NULL && (*link)->id != id) {
        link = &(*link)->next;
    }
    if (*link == NULL) {
        return NULL;
    }

    song = *link;
    *link = song->next;
    return song;
}

static void update_song_data(Song *song, const char *name, const char *artist,
                             const char *album, int durationSeconds)
{
    strcpy(song->name, name);
    strcpy(song->artist, artist);
    strcpy(song->album, album);
    song->durationSeconds = durationSeconds;
}

static void add_song(Song **head, int *nextSongId, int *idExhausted)
{
    char name[TEXT_LENGTH];
    char artist[TEXT_LENGTH];
    char album[TEXT_LENGTH];
    int duration;
    int assignedId;
    int status;

    print_header("ADD A SONG");
    if (*idExhausted) {
        printf("No more song IDs are available.\n");
        return;
    }

    if (!read_text("Song name: ", name, sizeof(name)) ||
        !read_text("Artist name: ", artist, sizeof(artist)) ||
        !read_text("Album name: ", album, sizeof(album)) ||
        !read_integer("Duration in seconds (1 or more): ", 1, INT_MAX, &duration)) {
        return;
    }

    status = append_song_data(head, nextSongId, idExhausted, name, artist,
                              album, duration, &assignedId);
    if (status == 0) {
        printf("No more song IDs are available.\n");
    } else if (status < 0) {
        printf("Unable to allocate memory for a new song.\n");
    } else {
        printf("Song added successfully with ID %d.\n", assignedId);
    }
}

static void display_playlist(const Song *head)
{
    const Song *current = head;
    int count = count_songs(head);

    print_header("YOUR PLAYLIST");
    if (head == NULL) {
        printf("The playlist is empty. Add a song to get started.\n");
        printf("Total songs: 0\n");
        return;
    }

    while (current != NULL) {
        print_song(current);
        current = current->next;
    }
    printf("------------------------------------------------------------\n");
    printf("Total songs: %d\n", count);
}

static void play_song(Song *head, Song **currentSong)
{
    int requestedId;
    Song *song;

    print_header("PLAY A SONG");
    if (head == NULL) {
        printf("The playlist is empty. There is nothing to play.\n");
        return;
    }
    if (!read_integer("Enter the song ID to play: ", 1, INT_MAX, &requestedId)) {
        return;
    }

    song = find_song_by_id(head, requestedId);
    if (song == NULL) {
        printf("No song found with ID %d.\n", requestedId);
        return;
    }

    *currentSong = song;
    printf("Now playing:\n");
    print_song(song);
}

static void play_next_song(Song *head, Song **currentSong)
{
    print_header("PLAY NEXT SONG");
    if (head == NULL) {
        printf("The playlist is empty. There is nothing to play.\n");
        return;
    }

    if (*currentSong == NULL) {
        *currentSong = head;
    } else if ((*currentSong)->next != NULL) {
        *currentSong = (*currentSong)->next;
    } else {
        *currentSong = head;
    }

    printf("Now playing:\n");
    print_song(*currentSong);
}

static void play_previous_song(Song *head, Song **currentSong)
{
    Song *song = head;
    Song *previous = NULL;

    if (head == NULL) {
        return;
    }

    while (song != NULL && song != *currentSong) {
        previous = song;
        song = song->next;
    }

    if (song == NULL) {
        *currentSong = head;
        while ((*currentSong)->next != NULL) {
            *currentSong = (*currentSong)->next;
        }
    } else if (previous != NULL) {
        *currentSong = previous;
    } else {
        *currentSong = head;
        while ((*currentSong)->next != NULL) {
            *currentSong = (*currentSong)->next;
        }
    }
}

static int contains_case_insensitive(const char *text, const char *query)
{
    size_t queryLength = strlen(query);
    const char *start = text;

    while (*start != '\0') {
        size_t index = 0;
        while (index < queryLength && start[index] != '\0' &&
               tolower((unsigned char)start[index]) ==
                   tolower((unsigned char)query[index])) {
            ++index;
        }
        if (index == queryLength) {
            return 1;
        }
        ++start;
    }
    return queryLength == 0;
}

static void search_songs(const Song *head)
{
    char query[TEXT_LENGTH];
    const Song *current = head;
    int matches = 0;

    print_header("SEARCH SONGS");
    if (head == NULL) {
        printf("The playlist is empty. There are no songs to search.\n");
        return;
    }
    if (!read_text("Enter a song name or artist name to search: ",
                   query, sizeof(query))) {
        return;
    }

    while (current != NULL) {
        if (contains_case_insensitive(current->name, query) ||
            contains_case_insensitive(current->artist, query)) {
            print_song(current);
            ++matches;
        }
        current = current->next;
    }

    if (matches == 0) {
        printf("No songs matched \"%s\".\n", query);
    } else {
        printf("Found %d matching song(s).\n", matches);
    }
}

static void delete_song(Song **head, Song **currentSong)
{
    int requestedId;
    Song *song;

    print_header("DELETE A SONG");
    if (*head == NULL) {
        printf("The playlist is empty. There is nothing to delete.\n");
        return;
    }
    if (!read_integer("Enter the song ID to delete: ", 1, INT_MAX, &requestedId)) {
        return;
    }

    song = unlink_song_by_id(head, requestedId);
    if (song == NULL) {
        printf("No song found with ID %d.\n", requestedId);
        return;
    }

    if (*currentSong == song) {
        *currentSong = song->next != NULL ? song->next : *head;
    }
    printf("Deleted song: %s (ID %d).\n", song->name, song->id);
    free(song);
}

static void update_song(Song *head)
{
    int requestedId;
    int duration;
    Song *song;
    char name[TEXT_LENGTH];
    char artist[TEXT_LENGTH];
    char album[TEXT_LENGTH];

    print_header("UPDATE SONG DETAILS");
    if (head == NULL) {
        printf("The playlist is empty. There is nothing to update.\n");
        return;
    }
    if (!read_integer("Enter the song ID to update: ", 1, INT_MAX, &requestedId)) {
        return;
    }
    song = find_song_by_id(head, requestedId);
    if (song == NULL) {
        printf("No song found with ID %d.\n", requestedId);
        return;
    }

    printf("Enter the new details for song ID %d.\n", requestedId);
    if (!read_text("New song name: ", name, sizeof(name)) ||
        !read_text("New artist name: ", artist, sizeof(artist)) ||
        !read_text("New album name: ", album, sizeof(album)) ||
        !read_integer("New duration in seconds (1 or more): ",
                      1, INT_MAX, &duration)) {
        return;
    }

    update_song_data(song, name, artist, album, duration);
    printf("Song ID %d updated successfully.\n", requestedId);
}

static void display_reverse(const Song *head)
{
    int count = count_songs(head);
    int index;
    const Song *current = head;
    const Song **stack;

    print_header("PLAYLIST IN REVERSE");
    if (head == NULL) {
        printf("The playlist is empty. There are no songs to display.\n");
        return;
    }

    if ((size_t)count > ((size_t)-1) / sizeof(*stack)) {
        printf("The playlist is too large for the reverse-display stack.\n");
        return;
    }
    stack = (const Song **)malloc((size_t)count * sizeof(*stack));
    if (stack == NULL) {
        printf("Unable to allocate memory for the reverse-display stack.\n");
        return;
    }

    /* Push every node, then pop to visit the nodes in reverse order. */
    index = 0;
    while (current != NULL) {
        stack[index++] = current;
        current = current->next;
    }
    while (index > 0) {
        print_song(stack[--index]);
    }
    free(stack);
}

static void display_statistics(const Song *head, const Song *currentSong)
{
    const Song *song = head;
    long long totalDuration = 0;
    int count = 0;

    print_header("PLAYLIST STATISTICS");
    while (song != NULL) {
        totalDuration += song->durationSeconds;
        ++count;
        song = song->next;
    }

    printf("Total songs: %d\n", count);
    printf("Total playlist duration: ");
    print_duration(totalDuration);
    printf("\n");
    if (currentSong == NULL) {
        printf("Currently playing: None\n");
    } else {
        printf("Currently playing: %s - %s (ID %d)\n",
               currentSong->name, currentSong->artist, currentSong->id);
    }
}

static int clear_song_nodes(Song **head, Song **currentSong)
{
    int removedCount = 0;

    while (*head != NULL) {
        Song *songToDelete = *head;
        *head = (*head)->next;
        free(songToDelete);
        ++removedCount;
    }
    *currentSong = NULL;
    return removedCount;
}

static int clear_playlist(Song **head, Song **currentSong)
{
    int removedCount = clear_song_nodes(head, currentSong);
    if (removedCount > 0) {
        printf("Playlist cleared. Removed %d song(s).\n", removedCount);
    } else {
        printf("The playlist is already empty.\n");
    }
    return removedCount;
}

#define JSON_LINE_SIZE 4096

static void skip_json_whitespace(const char **cursor)
{
    while (**cursor == ' ' || **cursor == '\t' || **cursor == '\r' ||
           **cursor == '\n') {
        ++(*cursor);
    }
}

static int parse_json_string(const char **cursor, char *output, size_t outputSize)
{
    size_t written = 0;

    if (**cursor != '"') {
        return 0;
    }
    ++(*cursor);

    while (**cursor != '\0' && **cursor != '"') {
        unsigned char character = (unsigned char)**cursor;
        if (character == '\\') {
            ++(*cursor);
            switch (**cursor) {
            case '"': character = '"'; break;
            case '\\': character = '\\'; break;
            case '/': character = '/'; break;
            case 'b': character = '\b'; break;
            case 'f': character = '\f'; break;
            case 'n': character = '\n'; break;
            case 'r': character = '\r'; break;
            case 't': character = '\t'; break;
            default: return 0;
            }
        }
        if (written + 1 >= outputSize) {
            return 0;
        }
        output[written++] = (char)character;
        ++(*cursor);
    }

    if (**cursor != '"') {
        return 0;
    }
    ++(*cursor);
    output[written] = '\0';
    return 1;
}

static int json_get_field(const char *json, const char *field,
                          char *output, size_t outputSize)
{
    const char *cursor = json;
    char key[64];

    skip_json_whitespace(&cursor);
    if (*cursor++ != '{') {
        return 0;
    }

    for (;;) {
        char value[JSON_LINE_SIZE];
        size_t valueLength;

        skip_json_whitespace(&cursor);
        if (*cursor == '}') {
            return 0;
        }
        if (!parse_json_string(&cursor, key, sizeof(key))) {
            return 0;
        }
        skip_json_whitespace(&cursor);
        if (*cursor++ != ':') {
            return 0;
        }
        skip_json_whitespace(&cursor);

        if (*cursor == '"') {
            if (!parse_json_string(&cursor, value, sizeof(value))) {
                return 0;
            }
        } else {
            const char *valueStart = cursor;
            while (*cursor != '\0' && *cursor != ',' && *cursor != '}' &&
                   *cursor != ' ' && *cursor != '\t' &&
                   *cursor != '\r' && *cursor != '\n') {
                ++cursor;
            }
            valueLength = (size_t)(cursor - valueStart);
            if (valueLength == 0 || valueLength >= sizeof(value)) {
                return 0;
            }
            memcpy(value, valueStart, valueLength);
            value[valueLength] = '\0';
        }

        if (strcmp(key, field) == 0) {
            valueLength = strlen(value);
            if (valueLength >= outputSize) {
                return 0;
            }
            memcpy(output, value, valueLength + 1);
            return 1;
        }

        skip_json_whitespace(&cursor);
        if (*cursor == ',') {
            ++cursor;
        } else if (*cursor != '}') {
            return 0;
        }
    }
}

static int json_get_integer(const char *json, const char *field, int *value)
{
    char text[64];
    char *end;
    long parsed;

    if (!json_get_field(json, field, text, sizeof(text)) || text[0] == '\0') {
        return 0;
    }
    errno = 0;
    parsed = strtol(text, &end, 10);
    if (*end != '\0' || errno == ERANGE || parsed < 1 || parsed > INT_MAX) {
        return 0;
    }
    *value = (int)parsed;
    return 1;
}

static int valid_json_text(const char *text)
{
    const unsigned char *character = (const unsigned char *)text;

    if (text[0] == '\0' || strlen(text) >= TEXT_LENGTH) {
        return 0;
    }
    while (*character != '\0') {
        if (*character < 0x20) {
            return 0;
        }
        ++character;
    }
    return 1;
}

static void json_write_string(const char *text)
{
    const unsigned char *character = (const unsigned char *)text;

    putchar('"');
    while (*character != '\0') {
        switch (*character) {
        case '"': fputs("\\\"", stdout); break;
        case '\\': fputs("\\\\", stdout); break;
        case '\b': fputs("\\b", stdout); break;
        case '\f': fputs("\\f", stdout); break;
        case '\n': fputs("\\n", stdout); break;
        case '\r': fputs("\\r", stdout); break;
        case '\t': fputs("\\t", stdout); break;
        default:
            if (*character < 0x20) {
                printf("\\u%04x", (unsigned int)*character);
            } else {
                putchar(*character);
            }
            break;
        }
        ++character;
    }
    putchar('"');
}

static void json_write_song(const Song *song)
{
    printf("{\"id\":%d,\"name\":", song->id);
    json_write_string(song->name);
    fputs(",\"artist\":", stdout);
    json_write_string(song->artist);
    fputs(",\"album\":", stdout);
    json_write_string(song->album);
    printf(",\"duration_seconds\":%d}", song->durationSeconds);
}

static void json_write_song_list(const Song *head)
{
    const Song *song = head;
    int first = 1;

    putchar('[');
    while (song != NULL) {
        if (!first) {
            putchar(',');
        }
        json_write_song(song);
        first = 0;
        song = song->next;
    }
    putchar(']');
}

static void json_write_reverse_songs(const Song *head, const Song **stack)
{
    const Song *song = head;
    int index = 0;
    int first = 1;

    while (song != NULL) {
        stack[index++] = song;
        song = song->next;
    }

    putchar('[');
    while (index > 0) {
        if (!first) {
            putchar(',');
        }
        json_write_song(stack[--index]);
        first = 0;
    }
    putchar(']');
}

static void json_write_response(const Song *head, const Song *currentSong,
                                int ok, const char *message, int includeReverse,
                                int includeMatches, const char *query,
                                int nextSongId, int idExhausted)
{
    int count = count_songs(head);
    const Song *song;
    long long totalDuration = 0;
    const Song **stack = NULL;

    if (includeReverse && count > 0) {
        if ((size_t)count > ((size_t)-1) / sizeof(*stack)) {
            ok = 0;
            message = "Playlist is too large to reverse.";
        } else {
            stack = (const Song **)malloc((size_t)count * sizeof(*stack));
            if (stack == NULL) {
                ok = 0;
                message = "Unable to allocate memory for reverse display.";
            }
        }
    }

    for (song = head; song != NULL; song = song->next) {
        totalDuration += song->durationSeconds;
    }

    fputs("{\"ok\":", stdout);
    fputs(ok ? "true" : "false", stdout);
    fputs(",\"message\":", stdout);
    json_write_string(message);
    fputs(",\"songs\":", stdout);
    json_write_song_list(head);
    fputs(",\"current_song_id\":", stdout);
    if (currentSong == NULL) {
        fputs("null", stdout);
    } else {
        printf("%d", currentSong->id);
    }
    printf(",\"statistics\":{\"count\":%d,\"duration_seconds\":%lld}",
           count, totalDuration);
    printf(",\"next_song_id\":%d,\"id_exhausted\":%s",
           nextSongId, idExhausted ? "true" : "false");

    if (includeMatches) {
        int first = 1;
        fputs(",\"matches\":[", stdout);
        for (song = head; song != NULL; song = song->next) {
            if (contains_case_insensitive(song->name, query) ||
                contains_case_insensitive(song->artist, query)) {
                if (!first) {
                    putchar(',');
                }
                json_write_song(song);
                first = 0;
            }
        }
        putchar(']');
    }

    if (includeReverse && stack != NULL) {
        fputs(",\"reverse_songs\":", stdout);
        json_write_reverse_songs(head, stack);
    } else if (includeReverse) {
        fputs(",\"reverse_songs\":[]", stdout);
    }

    fputs("}\n", stdout);
    free(stack);
}

static void json_error_response(Song *head, Song *currentSong, const char *message,
                                int nextSongId, int idExhausted)
{
    json_write_response(head, currentSong, 0, message, 0, 0, "",
                        nextSongId, idExhausted);
}

static int run_json_service(void)
{
    Song *head = NULL;
    Song *currentSong = NULL;
    int nextSongId = 1;
    int idExhausted = 0;
    char request[JSON_LINE_SIZE];

    while (fgets(request, sizeof(request), stdin) != NULL) {
        size_t length = strlen(request);
        char action[32];
        char message[TEXT_LENGTH] = "Playlist updated.";
        char name[TEXT_LENGTH];
        char artist[TEXT_LENGTH];
        char album[TEXT_LENGTH];
        char query[TEXT_LENGTH];
        int duration;
        int id;
        int ok = 1;
        int includeReverse = 0;
        int includeMatches = 0;

        if (length > 0 && request[length - 1] == '\n') {
            request[--length] = '\0';
        } else if (!feof(stdin)) {
            int character;
            while ((character = getchar()) != '\n' && character != EOF) {
                /* Discard an oversized request line. */
            }
            json_error_response(head, currentSong, "Request is too large.",
                                nextSongId, idExhausted);
            fflush(stdout);
            continue;
        }
        if (length > 0 && request[length - 1] == '\r') {
            request[--length] = '\0';
        }

        if (!json_get_field(request, "action", action, sizeof(action))) {
            json_error_response(head, currentSong, "Request must include an action.",
                                nextSongId, idExhausted);
            fflush(stdout);
            continue;
        }

        if (strcmp(action, "restore_song") == 0) {
            int restoredId;
            int status;
            if (!json_get_integer(request, "id", &restoredId) ||
                !json_get_field(request, "name", name, sizeof(name)) ||
                !json_get_field(request, "artist", artist, sizeof(artist)) ||
                !json_get_field(request, "album", album, sizeof(album)) ||
                !json_get_integer(request, "duration_seconds", &duration) ||
                !valid_json_text(name) || !valid_json_text(artist) ||
                !valid_json_text(album)) {
                ok = 0;
                strcpy(message, "Invalid song data for playlist recovery.");
            } else {
                status = restore_song_data(&head, &nextSongId, &idExhausted,
                                           restoredId, name, artist, album, duration);
                if (status == 0) {
                    ok = 0;
                    strcpy(message, "Invalid or duplicate song ID during playlist recovery.");
                } else if (status < 0) {
                    ok = 0;
                    strcpy(message, "Unable to allocate memory during playlist recovery.");
                } else {
                    strcpy(message, "Restored playlist song.");
                }
            }
        } else if (strcmp(action, "restore_cursor") == 0) {
            char exhaustedText[8];
            int restoredNextSongId;
            if (!json_get_integer(request, "next_song_id", &restoredNextSongId) ||
                !json_get_field(request, "id_exhausted", exhaustedText,
                                sizeof(exhaustedText)) ||
                (strcmp(exhaustedText, "true") != 0 &&
                 strcmp(exhaustedText, "false") != 0)) {
                ok = 0;
                strcpy(message, "Invalid playlist ID state during recovery.");
            } else if ((strcmp(exhaustedText, "true") == 0 &&
                        restoredNextSongId != INT_MAX) ||
                       restoredNextSongId < nextSongId ||
                       (idExhausted && strcmp(exhaustedText, "false") == 0)) {
                ok = 0;
                strcpy(message, "Inconsistent playlist ID state during recovery.");
            } else {
                nextSongId = restoredNextSongId;
                idExhausted = strcmp(exhaustedText, "true") == 0;
                strcpy(message, "Restored playlist ID state.");
            }
        } else if (strcmp(action, "state") == 0) {
            strcpy(message, "Playlist loaded.");
        } else if (strcmp(action, "add") == 0) {
            int assignedId;
            int status;
            if (!json_get_field(request, "name", name, sizeof(name)) ||
                !json_get_field(request, "artist", artist, sizeof(artist)) ||
                !json_get_field(request, "album", album, sizeof(album)) ||
                !json_get_integer(request, "duration_seconds", &duration) ||
                !valid_json_text(name) || !valid_json_text(artist) ||
                !valid_json_text(album)) {
                ok = 0;
                strcpy(message, "Enter valid song details and a positive duration.");
            } else {
                status = append_song_data(&head, &nextSongId, &idExhausted,
                                          name, artist, album, duration, &assignedId);
                if (status == 0) {
                    ok = 0;
                    strcpy(message, "No more song IDs are available.");
                } else if (status < 0) {
                    ok = 0;
                    strcpy(message, "Unable to allocate memory for a new song.");
                } else {
                    snprintf(message, sizeof(message), "Added song with ID %d.", assignedId);
                }
            }
        } else if (strcmp(action, "search") == 0) {
            if (!json_get_field(request, "query", query, sizeof(query)) ||
                !valid_json_text(query)) {
                ok = 0;
                strcpy(message, "Enter a search term.");
            } else {
                includeMatches = 1;
                snprintf(message, sizeof(message), "Search results for \"%s\".", query);
            }
        } else if (strcmp(action, "play") == 0) {
            if (!json_get_integer(request, "id", &id)) {
                ok = 0;
                strcpy(message, "Enter a valid song ID.");
            } else {
                Song *selected = find_song_by_id(head, id);
                if (selected == NULL) {
                    ok = 0;
                    strcpy(message, "Song not found.");
                } else {
                    currentSong = selected;
                    strcpy(message, "Now playing.");
                }
            }
        } else if (strcmp(action, "next") == 0) {
            if (head == NULL) {
                ok = 0;
                strcpy(message, "The playlist is empty.");
            } else {
                currentSong = currentSong == NULL || currentSong->next == NULL
                                  ? head
                                  : currentSong->next;
                strcpy(message, "Playing the next song.");
            }
        } else if (strcmp(action, "previous") == 0) {
            if (head == NULL) {
                ok = 0;
                strcpy(message, "The playlist is empty.");
            } else {
                play_previous_song(head, &currentSong);
                strcpy(message, "Playing the previous song.");
            }
        } else if (strcmp(action, "delete") == 0) {
            Song *removed;
            if (!json_get_integer(request, "id", &id)) {
                ok = 0;
                strcpy(message, "Enter a valid song ID.");
            } else {
                removed = unlink_song_by_id(&head, id);
                if (removed == NULL) {
                    ok = 0;
                    strcpy(message, "Song not found.");
                } else {
                    if (currentSong == removed) {
                        currentSong = removed->next != NULL ? removed->next : head;
                    }
                    snprintf(message, sizeof(message), "Deleted song with ID %d.", id);
                    free(removed);
                }
            }
        } else if (strcmp(action, "update") == 0) {
            Song *song;
            if (!json_get_integer(request, "id", &id) ||
                !json_get_field(request, "name", name, sizeof(name)) ||
                !json_get_field(request, "artist", artist, sizeof(artist)) ||
                !json_get_field(request, "album", album, sizeof(album)) ||
                !json_get_integer(request, "duration_seconds", &duration) ||
                !valid_json_text(name) || !valid_json_text(artist) ||
                !valid_json_text(album)) {
                ok = 0;
                strcpy(message, "Enter valid song details and a positive duration.");
            } else if ((song = find_song_by_id(head, id)) == NULL) {
                ok = 0;
                strcpy(message, "Song not found.");
            } else {
                update_song_data(song, name, artist, album, duration);
                strcpy(message, "Song details updated.");
            }
        } else if (strcmp(action, "reverse") == 0) {
            includeReverse = 1;
            strcpy(message, "Playlist reversed for display.");
        } else if (strcmp(action, "clear") == 0) {
            int removedCount = clear_song_nodes(&head, &currentSong);
            snprintf(message, sizeof(message), "Cleared %d song(s).", removedCount);
        } else {
            ok = 0;
            strcpy(message, "Unknown playlist action.");
        }

        json_write_response(head, currentSong, ok, message,
                            includeReverse, includeMatches, query,
                            nextSongId, idExhausted);
        fflush(stdout);
    }

    clear_song_nodes(&head, &currentSong);
    return 0;
}
