# report(1)

## NAME

sg report — what went wrong and which files weren't recognised, as a text to email

## SYNOPSIS

    sg report [DATA_DIR] [--headers]

## DESCRIPTION

Writes one plain-text file, `output/report.txt` in the data folder
(default: the configured family's), and prints it. **Nothing is sent.**
Read it, then email it, as text or as an attachment, to

    cj.sveningsson+synthetic@gmail.com

Yes, the plus and what follows it are part of the address. The report's
head has the address and a subject line to copy: the version, the last
build's status and the first problem's fingerprint. A report is deleted
once its problem is fixed, and after 90 days at most.

It holds:

1. **Version:** the code that made the last build, the system, Python and
   locale, when it ran and how long it took, and whether it finished.
2. **Steps:** how each pipeline step ended (`BUILD.json`, pipeline(1)), why
   each one that was skipped lacks what it needs, and each error and
   warning.
3. **Files received:** how many files each format identified, how many of
   each other type were not looked into (images, PDFs, saved pages), and
   how much of each kind of data the settings wire up (check(1)), which
   says why a step was skipped.
4. **Files not recognised:** the tables and texts no format identifies,
   files of one form together: type, encoding, columns, masked values and
   the known format they resemble (intake(1)). The first 15 forms are
   described, the rest named by fingerprint.

**Fingerprint:** eight characters in front of each problem, made from what
is wrong and nothing of whose it is: a step and its masked error, or a
file's type and its set of masked column headers. Everyone with the same
problem gets the same one, so reports can be counted by it.

**What is left out.** Letters shown as `a` and digits as `9` stand for
something of yours. A word of an error is kept when it is one of the
code's own messages', an ordinary English word, or a count of up to three
digits, so that a message still reads as a sentence; a word of a column
header only when a shipped rule pack has it (rules(5)). File names,
paths, names, kits, years and values are never in it. You read the report
before sending it, so read it through.

start(1) writes the file after every build, and the home page links to it.
intake(1) and pipeline(1) mention `sg report` when they meet something
it could describe.

## OPTIONS

`--headers` — show the unknown files' column headers in full. They say
most about a new format, but a table can have people as headers, so read
them before sending.

## FILES

*DATA_DIR*`/output/BUILD.json`, *DATA_DIR*`/input/` (read),
*DATA_DIR*`/output/report.txt` (written over by each run).

## SEE ALSO

intake(1), pipeline(1), rules(5), docs/design/distribution.md (section 5).
