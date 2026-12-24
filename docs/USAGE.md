# Using `timeleft`

`timeleft` shows how much of the current period has already passed, how much is
left, and a bar to see it at a glance. This page is the full command reference;
see [the README](../README.md) for what the tool is and how to install it.

## Synopsis

```console
timeleft [OPTIONS] [PERIOD ...]
```

With no options it prints one line per default period - `day`, `week`, `month`,
`quarter`, `year` - with a progress bar, the percentage elapsed, and the time
remaining.

```console
$ timeleft --at 2026-11-09T12:00
day     [████████████░░░░░░░░░░░░░]  50.0%  12h 00m left
week    [█░░░░░░░░░░░░░░░░░░░░░░░░]   7.1%  6d 12h left
month   [███████░░░░░░░░░░░░░░░░░░]  28.3%  21d 12h left
quarter [██████████░░░░░░░░░░░░░░░]  42.9%  52d 12h left
year    [█████████████████████░░░░]  85.6%  52d 12h left
```

The examples below pin `--at 2026-11-09T12:00` so their output is stable. Drop
the flag to evaluate the real current moment.

## Periods

| Period    | Short        | Plural     | In the default report |
| --------- | ------------ | ---------- | --------------------- |
| `minute`  | `min`, `mins`| `minutes`  | no - opt in           |
| `hour`    | `h`, `hr`    | `hours`    | no - opt in           |
| `day`     | `d`          | `days`     | yes                   |
| `week`    | `w`, `wk`    | `weeks`    | yes                   |
| `month`   | `m`, `mo`    | `months`   | yes                   |
| `quarter` | `q`, `qtr`   | `quarters` | yes                   |
| `year`    | `y`, `yr`    | `years`    | yes                   |

- Case does not matter: `Week`, `WEEK` and `w` are the same period.
- The longer abbreviations also take a plural `s`: `mins`, `hrs`, `wks`,
  `mos`, `qtrs`, `yrs`.
- `m` stays short for `month`; write `min` or `mins` for minutes.
- Repeats are printed once, in the order you first named them. Periods can be
  separated by commas instead of spaces: `timeleft day,week`.

## Choosing periods

```console
$ timeleft week month               # only these two
$ timeleft d w y                    # short forms
$ timeleft days hours               # plurals work too
$ timeleft minute                   # the current clock minute, opt-in
$ timeleft hour                     # the current clock hour, opt-in
$ timeleft day,week                 # commas work as separators too
```

## Output modes

| Mode           | Flag              | Output                                     |
| -------------- | ----------------- | ------------------------------------------ |
| Table          | *(default)*       | bar, elapsed %, remaining time             |
| Plain table    | `-p`, `--plain`   | elapsed % and remaining time, no bar       |
| ASCII bar      | `-a`, `--ascii`   | bar drawn with `#` and `-`                 |
| Countdown      | `-c`, `--countdown` | remaining time only, one line per period |
| Percentage     | `--percent`       | elapsed percentage only                    |
| Left percent   | `--percent-left`  | percentage still ahead only                |
| Seconds left   | `--seconds-left`  | remaining seconds, one per line            |
| Fraction       | `--fraction`      | elapsed share from 0 to 1, one per line    |
| Elapsed        | `-e`, `--elapsed` | time already spent only                    |
| Until          | `--until WHEN`    | one line: time left until `WHEN`           |
| Since          | `--since WHEN`    | one line: time elapsed since `WHEN`        |
| Total          | `--total`         | total length of each period, one per line  |
| Start          | `--start`         | start timestamp of each period, one per line |
| End            | `--end`           | end timestamp of each period, one per line |
| Template       | `-F`, `--format TEMPLATE` | each period rendered through `TEMPLATE` |
| JSON           | `-j`, `--json`    | structured output                          |

`--countdown`, `--percent`, `--percent-left`, `--seconds-left`, `--fraction`,
`--elapsed`, `--total`, `--start`, `--end`, `--format`, `--until` and
`--since` are mutually exclusive.
`--json` takes over the formatting whenever it is present.

```console
$ timeleft --at 2026-11-09T12:00 --plain day
day      50.0%  12h 00m left

$ timeleft --at 2026-11-09T12:00 --ascii day
day     [############-------------]  50.0%  12h 00m left

$ timeleft --at 2026-11-09T12:00 --countdown day week
12h 00m
6d 12h

$ timeleft --at 2026-11-09T12:00 --percent day week
50.0%
7.1%

$ timeleft --at 2026-11-09T12:00 --percent-left day week
50.0%
92.9%

$ timeleft --at 2026-11-09T12:00 --seconds-left day week
43200
561600

$ timeleft --at 2026-11-09T14:30 --precision 2 --percent-left day
39.58%

$ timeleft --at 2026-11-09T12:00 --elapsed day week
12h 00m
12h 00m

$ timeleft --at 2026-11-09T12:00 --total day year
1d 00h
365d 00h
```

The value-only modes are meant to be pasted into status bars, scripts or shell
prompts, e.g. `$(timeleft --countdown day)`. Add `--labels` to keep the period
name on each line, which helps when a widget shows more than one period
(`--labels` cannot be combined with `--format`; use `{period}` there instead):

```console
$ timeleft --at 2026-11-09T12:00 --countdown --labels day week
day 12h 00m
week 6d 12h
```

Percentages show one decimal place by default. `--precision N` sets the number
of decimals (0 to 6) for the table, `--percent` and the `percent` field in JSON.
`--percent-left` reports the complement of the same percentage.

```console
$ timeleft --at 2026-11-09T14:30 --precision 2 --plain day
day      60.42%  9h 30m left

$ timeleft --at 2026-11-09T14:30 --precision 0 --percent day
60%
```

## Template output: `--format TEMPLATE`

`-F`, `--format TEMPLATE` renders each requested period through a Python
`str.format` template, printing one line per period in the order requested.
Literal text stays as-is, and doubled braces produce a literal brace.

```console
$ timeleft --at 2026-11-09T12:00 --format '{period}: {remaining} left ({percent}%)' day week
day: 12h 00m left (50.0%)
week: 6d 12h left (7.1%)

$ timeleft --at 2026-11-09T14:30 --format '{{{period}}}={fraction}' day
{day}=0.604167
```

Available placeholders are `{period}`, `{start}`, `{end}`, `{total_seconds}`,
`{total}`, `{fraction}`, `{percent}`, `{percent_left}`, `{elapsed_seconds}`,
`{elapsed}`, `{remaining_seconds}` and `{remaining}`. They carry the same
values as the JSON fields and the matching value-only modes: `{percent}` and
`{percent_left}` use `--precision`, `{fraction}` always has six decimals, and
the `*_seconds` fields are whole numbers. Placeholders are preformatted text,
so a format spec pads or aligns the result, e.g. `{percent:>8}`.

```console
$ timeleft --at 2026-11-09T12:00 --format '{start} -> {end}: {elapsed} of {total} ({percent}%)' day
2026-11-09T00:00:00 -> 2026-11-10T00:00:00: 12h 00m of 1d 00h (50.0%)
```

`--format` cannot be combined with the other value-only modes or with
`--until`/`--since`; `--json` takes over when both are given. `--labels` is
rejected with `--format`, since `{period}` already puts the period name in the
line. Templates are checked before anything is printed: an empty template, an
unknown placeholder, an empty `{}`, an unmatched brace or a format spec that
does not fit the text is a usage error (exit `2`) that names the problem.

## Progress bar

`-w`, `--width N` sets the bar width in characters (default `25`, minimum `1`).
`--width auto` sizes the bar to the terminal so the whole row fits on one line;
when the output is not a terminal it falls back to the default width.

```console
$ timeleft --at 2026-11-09T12:00 --width 10 day
day     [█████░░░░░]  50.0%  12h 00m left
```

Bars use `█`/`░` by default. `--ascii` switches to `#`/`-`, and the bar falls
back to ASCII automatically when the output encoding cannot represent the block
characters. `--bar-style` picks the characters explicitly: `unicode`, `ascii`,
`dot` (`●`/`○`), `line` (`━`/`─`), `pipe` (`|`/space), `shade` (`▓`/`░`),
`blocks` (`▰`/`▱`), `diamonds` (`◆`/`◇`), `arrows` (`▶`/`▷`), `squares`
(`■`/`□`), `triangles` (`▲`/`△`), `plus` (`✚`/`✕`) or `hearts` (`♥`/`♡`).

`--partial` fills the leading empty cell with an eighth block, so the bar moves
in smaller steps instead of jumping a whole character. It works only with the
default `unicode` style and cannot be combined with `--ascii` or another
`--bar-style`.

```console
$ timeleft --at 2026-11-09T14:45 --width 10 --partial day
day     [██████▏░░░]  61.5%  9h 15m left
```

## Colors

`--color {auto,always,never}` colors the bar and the percentage by how much of
the period has gone: green below 50%, yellow from 50% to 80%, red above that.
`--warn PERCENT` and `--crit PERCENT` move those two boundaries.
`auto` (the default) colors only when writing to a terminal, and stays plain
when `NO_COLOR` is set or `TERM` is `dumb`. `always` and `never` force the
choice. Colors need a terminal that understands ANSI escapes; `--watch` keeps
them on every redraw.

```console
$ timeleft --color always --at 2026-11-09T12:00 day
$ timeleft --color always --warn 30 --crit 70 day
```

## Weeks

Weeks start on Monday by default. `--week-start DAY` accepts any weekday name,
its first three letters or a longer abbreviation such as `tues` or `thurs`, and
applies to the current week and to week targets used by `--at` and `--until`.

```console
$ timeleft --at 2026-11-09T12:00 week
week    [█░░░░░░░░░░░░░░░░░░░░░░░░]   7.1%  6d 12h left

$ timeleft --at 2026-11-09T12:00 --week-start sunday week
week    [█████░░░░░░░░░░░░░░░░░░░░]  21.4%  5d 12h left
```

## Picking the moment: `--at WHEN`

By default every report is evaluated at "now". `--at` evaluates at a different
moment; the formats below are all understood.

### ISO 8601 timestamps

```console
$ timeleft --at 2026-11-09T12:00 day
$ timeleft --at 2026-11-09T12:00:00 day
$ timeleft --at 2026-11-09T11:00Z day      # UTC, converted to local time
$ timeleft --at 2026-11-09T12:00+02:00 day # explicit offset, converted to local
$ timeleft --at 2026-11 day               # first moment of that month
$ timeleft --at 2026 day                  # first moment of that year
$ timeleft --at 2026-1-9 day              # leading zeros are optional
$ timeleft --at 2026-W46-1 day            # ISO week date (week 46, Monday)
$ timeleft --at 20261109T1200 day         # compact form, same moment
$ timeleft --at "2026-11-09 12:00" day    # a space between date and time
$ timeleft --at 2026-11-09T12:00+0200 day # the offset colon is optional too
```

### An epoch timestamp

A leading `@` reads a Unix timestamp, in seconds or milliseconds, in local time:

```console
$ timeleft --at @1700000000 day
$ timeleft --until @1700000000000
```

### A clock time today

```console
$ timeleft --at 15:30 day
$ timeleft --at 6:30pm day
$ timeleft --at 9:30p day                # the m in am/pm is optional
$ timeleft --at 18.30 day                # a dot also separates hours and minutes
$ timeleft --at 6.30pm day
$ timeleft --at noon day
$ timeleft --at midnight day
$ timeleft --at "5 o'clock" day
$ timeleft --at "5 o'clock pm" day
$ timeleft --at 9 day                  # a bare hour from 0 to 23
$ timeleft --at "tomorrow at 9" day
$ timeleft --until 24:00                 # the coming midnight
$ timeleft --at "dec 31 at 24:00" day
$ timeleft --at now --countdown day      # the current moment
```

`12 noon` and `12 midnight` spell out the named clocks the way people say
them; `12 midday` works too:

```console
$ timeleft --at "tomorrow at 12 noon" day
$ timeleft --at "12 midnight" day
```

Half and quarter phrases work too, with or without a day anchor:

```console
$ timeleft --at "half past 3" day
$ timeleft --at "quarter past 4pm" day
$ timeleft --at "quarter to 5" day
$ timeleft --at "10 to 5" day
$ timeleft --at "20 past 4" day
$ timeleft --at "tomorrow half past 3" day
$ timeleft --at "half past 3 in the afternoon" day
$ timeleft --at "quarter to 5 in the evening" day
$ timeleft --at "quarter after 4pm" day
$ timeleft --at "ten after five" day
$ timeleft --at "quarter after noon" day
```

`after` means the same as `past`. Numbers may be spelled out, and `o'clock`
works like a bare hour:

```console
$ timeleft --at "ten to five" day
$ timeleft --at "twenty past four" day
$ timeleft --at "twenty five to five" day
$ timeleft --at "a quarter to nine" day
$ timeleft --at "five o'clock" day
$ timeleft --at "tomorrow half past seven" day
```

An hour can also name its half of the day with `in the morning`,
`in the afternoon`, `in the evening` or `at night`:

```console
$ timeleft --at "9 in the morning" day
$ timeleft --at "9:30 in the evening" day
$ timeleft --at "10 at night" day
$ timeleft --at "tomorrow 9 in the morning" day
$ timeleft --at "next friday at 7 in the evening" day
```

### Offsets from now

A sign followed by one or more number+unit pairs. Units are `s`, `m`, `h`,
`d` and `w`; decimals are allowed.

```console
$ timeleft --at +90m day
$ timeleft --at -45m day
$ timeleft --at +2h30m day
$ timeleft --at "+2h 30m" day
$ timeleft --at +1.5h day
```

Calendar units `mo`/`mon`/`month`/`months`, `q`/`qtr`/`quarter`/`quarters`
(three months) and `y`/`yr`/`year`/`years` move whole months, so month lengths
and leap years are respected. They may be combined with the shorter units and
with each other:

```console
$ timeleft --at +2mo day
$ timeleft --at -1y day
$ timeleft --at "+1y 2mo" day
$ timeleft --at "+1mo 90m" day
$ timeleft --at "+2 quarters" day
```

A fractional calendar amount such as `+1.5mo` is rejected. The short units have
to follow the sign and number directly (`+2h`, not `+2 h`), but a spelled-out
unit works after a sign too:

```console
$ timeleft --at "+2 days" day
$ timeleft --at "-1 week" day
```

### Natural language offsets

```console
$ timeleft --at "in 2 hours" day
$ timeleft --at "2 weeks ago" day
$ timeleft --at "45 minutes from now" day
$ timeleft --at "in half an hour" day
$ timeleft --at "a quarter of an hour" day
$ timeleft --at "three quarters of an hour" day
$ timeleft --at "in an hour and a half" day
$ timeleft --at "in 1 hour 30 minutes" day
$ timeleft --at "in a fortnight" day
$ timeleft --at "in a week and a half" day
$ timeleft --at "a week and a half ago" day
$ timeleft --at "in 2 days and a half" day
$ timeleft --at "2 and a half weeks ago" day
$ timeleft --at "in a couple of hours" day
$ timeleft --at "a few days ago" day
```

Numbers can be spelled out as well as written in digits:

```console
$ timeleft --at "in two hours" day
$ timeleft --at "three days ago" day
$ timeleft --at "in twenty five minutes" day
$ timeleft --at "in one month" day
$ timeleft --at "in a quarter" day
$ timeleft --at "two quarters from now" day
$ timeleft --at "a quarter ago" day
```

Parts add up, and `a`/`an`/`one` mean one. A phrase must be a valid offset:
contradictions such as `in 2 hours ago` and unknown units such as
`in 2 parsecs` are rejected.

Months and years are calendar-aware, so month lengths and leap years do not
drift:

```console
$ timeleft --at "in 2 months" day
$ timeleft --at "in a month" day
$ timeleft --at "1 year 2 months ago" day
$ timeleft --at "in 1 month" day      # 31 Jan becomes 29 Feb in a leap year
```

### Day keywords

```console
$ timeleft --at now day
$ timeleft --at today day
$ timeleft --at tomorrow day
$ timeleft --at yesterday day
$ timeleft --at "day after tomorrow" day
$ timeleft --at "day before yesterday" day
```

### Parts of the day

`morning`, `afternoon`, `evening`, `night` and `tonight` stand for fixed clock
times: 09:00, 15:00, 19:00, 22:00 and 21:00. They work on their own or after a
day keyword, `this` or a weekday, and a plain clock time after one overrides
the fixed hour. A clock hour can also name its half of the day, as in
`9 in the morning` or `9 at night`; `12 at night` is midnight and
`12 in the afternoon` is noon:

```console
$ timeleft --at morning day
$ timeleft --at "tomorrow morning" day
$ timeleft --at "yesterday evening" day
$ timeleft --at "friday night" day
$ timeleft --at "tomorrow morning at 7" day
```

### Named dates

Well-known dates resolve to their next occurrence: `christmas` (or `xmas`),
`new year` (`new year's`, `new years`), `halloween`, `valentine's day`
(`valentine's`, `valentines`), `april fools day`, `pi day`, `juneteenth`,
`boxing day`, `leap day`, `independence day`, `st patrick's day`, `earth day`,
`cinco de mayo`, `groundhog day`, `guy fawkes day` (`guy fawkes night`,
`bonfire night`) and `bastille day`. The eves `christmas eve` (`xmas eve`),
`new year's eve` (`new years eve`, `nye`) are named dates too.

```console
$ timeleft --at christmas --countdown year
$ timeleft --until "independence day"
$ timeleft --at "st patrick's day at noon" day
$ timeleft --until nye
```

Add a year, with or without `in`, to pin any of these dates, the moving
holidays, or an Easter day: `christmas 2027`, `christmas in 2027`,
`thanksgiving 2027`, `good friday 2027`. A date that does not exist that year,
such as `leap day 2027`, is an error.

```console
$ timeleft --until "christmas 2027"
$ timeleft --at "thanksgiving in 2027 at 5pm" day
```

Prefix `next` or `last` to skip past the nearest occurrence and take the one a
year on either side: `next christmas`, `last thanksgiving`, `next good friday`,
`last easter`. This works whether or not today is the date itself.

```console
$ timeleft --until "next christmas"
$ timeleft --since "last easter"
```

A named date can be shifted by a day with `day after` or `day before`, and a
clock time can follow as usual:

```console
$ timeleft --until "day after christmas"
$ timeleft --at "the day before christmas at 9am" day
```

Moving holidays follow the next occurrence too: `thanksgiving` (fourth Thursday
of November), `mother's day` (second Sunday of May), `father's day` (third
Sunday of June), `memorial day` (last Monday of May), `labor day` (first Monday
of September), `columbus day` (second Monday of October), `martin luther king
day` (third Monday of January) and `presidents day` (third Monday of February).

```console
$ timeleft --until thanksgiving
$ timeleft --at "mother's day at noon" day
```

Easter moves too, and the days around it are named relative to Easter Sunday:
`easter`, `easter sunday`, `easter monday`, `easter eve`, `good friday`,
`holy saturday`, `palm sunday`, `maundy thursday`, `ash wednesday` (46 days
before), `ascension day` (39 days after) and `pentecost`/`whit sunday` (49 days
after). All of them mean the next occurrence; the Easter date uses the
Gregorian computus, so it works for any year.

```console
$ timeleft --until good friday
$ timeleft --at "easter monday at noon" day
$ timeleft --until "palm sunday"
```

### Quarter names

`q1` to `q4`, `quarter 1` to `quarter 4` and `first` to `fourth quarter`
name the start of that quarter. Without a year the next such start is used;
write the year to pin it.

```console
$ timeleft --until q1
$ timeleft --at "q4 2026" day
```

### Month and day names

A month name with a day number names that date. Without a year it means the
next such date, so a countdown to Christmas keeps working in January; write
the year out to pin it. A date that only exists in some years, such as
`feb 29`, skips ahead to the next year where it does. A leading `the` is
optional, as in `the 25th of december`, and a clock time can follow as usual.

```console
$ timeleft --until "dec 25"
$ timeleft --until "25 december at noon"
$ timeleft --at "december 25 2027" day
```

The day number may also be spelled out before the month, with an optional
leading `the`, year and clock time:

```console
$ timeleft --until "the first of May"
$ timeleft --at "second of january at noon" day
$ timeleft --until "twenty fifth of december 2027"
```

A month name alone names the first of that month, and `next`, `last` and `this`
pick the year: `next january`, `last december`, `this january`. `next` is the
coming month, `last` the most recent one that has already started, and `this`
the month in the current calendar year.

```console
$ timeleft --until "next january"
$ timeleft --at "last december" day
$ timeleft --until "this january"
```

### Day of the month

An ordinal day number names that day in the current month. If it has already
passed, or the month is too short for it, the next month where the day exists
is used. `of next month`, `of last month` and `of this month` pick a different
month; with no modifier the current month is meant. The modifier may also
come first, as in `next month 15th`. A day that does not fit the chosen month
is an error.

```console
$ timeleft --until "the 25th"
$ timeleft --at "1st" day
$ timeleft --until "25th of next month"
$ timeleft --until "next month 15th"
$ timeleft --at "1st of last month" day
$ timeleft --at "the 3rd of the month" day
```

The day number may be spelled out here too, either before or after the
month:

```console
$ timeleft --until "the first of next month"
$ timeleft --at "next month's first at noon" day
$ timeleft --until "twenty fifth of last month"
```

### Weekends

`weekend` and `this weekend` mean the coming Saturday at midnight (today if it
is Saturday). `next weekend` is the Saturday after that, one week later, and
`last weekend` is the Saturday one week before. `weekend after next` and
`weekend before last` move two weeks out.

```console
$ timeleft --at "this weekend" day
$ timeleft --until "next weekend"
$ timeleft --until "weekend after next"
```

### Weekdays

A weekday name means the next occurrence of that day, counting today. Short
forms such as `tues`, `weds` and `thurs` and plurals such as `mondays` work
too. Add `this`, `next` or `last` to move the day, and a clock time to pick a
moment on that day (`at` is optional, and a comma before the time is fine):

```console
$ timeleft --at friday day
$ timeleft --at mondays day
$ timeleft --at "next friday 9am" day
$ timeleft --at "last tuesday 15:00" day
$ timeleft --at "tomorrow 09:00" day
$ timeleft --at "tomorrow at 9am" day
$ timeleft --at "monday, 9am" day
```

A weekday can also be placed in a named week with `next week`, `this week` or
`last week`: write the weekday first (`friday of next week`) or the week first
(`next week friday`). The weekday is then taken from that week's Monday to
Sunday span, following `--week-start`, and a clock time composes as usual:

```console
$ timeleft --at "monday next week" day
$ timeleft --at "friday of next week at 9am" day
$ timeleft --at "next week tuesday" day
```

An ordinal (`first` to `fifth`, or `1st` to `5th`, or `last`) and a weekday
pick the nth such weekday of a month or year; `the` before the period is
optional, and a weekday that does not occur that many times is an error. A year number works in place of `month`/`year`, meaning
January (or December for `last`) of that year. A month name picks that month
instead; without a year it means the next such weekday, rolling into the
following year once the month has passed, while a trailing year pins it:

```console
$ timeleft --at "first monday of next month" day
$ timeleft --until "last friday of the month"
$ timeleft --at "second tuesday of the year" day
$ timeleft --until "last friday of 2027"
$ timeleft --until "fourth thursday of november"
$ timeleft --at "last friday of december at 5pm" day
$ timeleft --until "first monday of march 2027"
$ timeleft --until "4th thursday of november 2027"
$ timeleft --at "1st monday of next month" day
```

`friday the 13th` finds the next Friday that falls on the 13th. `next` skips a
Friday the 13th that is today, and `last` picks the most recent one in the
past:

```console
$ timeleft --until "friday the 13th"
$ timeleft --at "next friday the 13th at 9am" day
$ timeleft --since "last friday the 13th"
```

### Period ends and starts

`--at` and `--until` also accept period boundaries, and any of them can carry
a clock time after `at`:


| Phrase                                   | Shorthand            |
| ---------------------------------------- | -------------------- |
| end of hour / day / week / month / quarter / year | `eoh`, `eod`, `eow`, `eom`, `eoq`, `eoy` |
| start of hour / day / week / month / quarter / year | `soh`, `sod`, `sow`, `som`, `soq`, `soy` |
| middle of hour / day / week / month / quarter / year | |
| last day of day / week / month / quarter / year | |
| first day of day / week / month / quarter / year | |
| last day of next / last / this day / week / month / quarter / year | |
| first day of next / last / this day / week / month / quarter / year | |

```console
$ timeleft --at eow day        # evaluate at the end of the current week
$ timeleft --at "start of month" day
$ timeleft --until "last day of the month"
$ timeleft --at "first day of the week" day
```

Boundaries also accept a day-relative anchor, so a time string can be given
without a fixed date. The anchor may be a day keyword, a weekday with an
optional `next`, `last` or `this`, or `day` followed by a day keyword:

```console
$ timeleft --until "end of today"
$ timeleft --at "start of tomorrow" day
$ timeleft --until "middle of today"
$ timeleft --until "end of day tomorrow"
$ timeleft --at "start of next monday" day
$ timeleft --until "middle of friday"
```

A boundary can also name a month or a year: `end of december`,
`start of january`, `last day of december 2027`, `end of 2027`,
`first day of 2027`. Without a year the next such month is used; inside that
month its current start and end apply:

```console
$ timeleft --until "end of december"
$ timeleft --until "last day of december 2027"
$ timeleft --at "start of 2027" day
$ timeleft --at "end of january at 9am" day
```

`middle of` (also `middle of the` / `middle of this`) is the exact halfway
point, so `middle of day` is noon and `middle of week` lands on Thursday noon
for a Monday week start. `next` and `last` shift the period first, so
`middle of next week` is the halfway point of the following week:

```console
$ timeleft --until "middle of next week"
$ timeleft --at "middle of last month" day
```

### Next, last and this periods

`next`, `last` and `this` combine with any period name to pick a boundary one
period away from the current one; `start of` and `end of` narrow it further.

```console
$ timeleft --at "last week" day
$ timeleft --until "start of next month"
$ timeleft --at "end of next quarter" day
$ timeleft --at "this year" day
```

`first day of` and `last day of` take the same shift, so they pick the start or
the end of the neighbouring period:

```console
$ timeleft --until "first day of next month"
$ timeleft --until "last day of next month"
$ timeleft --at "first day of last week" day
```

`after next` reaches one period further than `next`: `week after next`,
`month after next`, `year after next`, and the rest. The same boundaries apply:

```console
$ timeleft --at "week after next" day
$ timeleft --until "end of month after next"
$ timeleft --at "start of year after next" day
$ timeleft --until "last day of week after next"
```

### An offset from another target

`after`, `before` and `from` shift a moment phrase by an offset, written as
`<offset> after <target>`, `<offset> before <target>` or `<offset> from
<target>`. The offset is any natural-language offset (`3 days`, `a week`,
`half an hour`) and the target is any moment phrase these docs describe:

```console
$ timeleft --until "2 weeks from friday"
$ timeleft --at "3 days after christmas" day
$ timeleft --at "a week from tomorrow at 9am" day
$ timeleft --until "3 days before end of month"
```

### Combining an offset with a clock time

Any moment phrase can be followed by `at` and a clock time, which replaces the
time of day:

```console
$ timeleft --at "in 2 days at 09:00" day
$ timeleft --at "2 days ago at 7pm" day
$ timeleft --at "in 1 month at noon" day
```

## Countdown to a moment: `--until WHEN`

`--until` prints only how long is left until `WHEN`. It accepts every format
`--at` accepts, plus the period-boundary phrases above, and measures from the
moment `--at` selects (or from now).

```console
$ timeleft --at 2026-11-09T12:00 --until eod
12h 00m

$ timeleft --at 2026-11-09T12:00 --until eow
6d 12h

$ timeleft --at 2026-11-09T12:00 --until 2026-12-25T00:00
45d 12h
```

A target in the past reports `0s`. With `--json` the result is an object:

```json
{
  "now": "2026-11-09T12:00:00",
  "until": "2026-12-01T00:00:00",
  "remaining_seconds": 1857600,
  "remaining": "21d 12h"
}
```

## Time since a moment: `--since WHEN`

`--since` is the mirror image of `--until`: it prints only how long has passed
since `WHEN`. It accepts the same formats, including the period boundaries, and
measures from the moment `--at` selects (or from now). A moment in the future
reports `0s`.

```console
$ timeleft --at 2026-11-09T12:00 --since sod
12h 00m

$ timeleft --at 2026-11-09T12:00 --since "start of month"
8d 12h

$ timeleft --at 2026-11-09T12:00 --json --since 2026-11-01T00:00
{
  "now": "2026-11-09T12:00:00",
  "since": "2026-11-01T00:00:00",
  "elapsed_seconds": 734400,
  "elapsed": "8d 12h"
}
```

## Live redraw: `--watch INTERVAL`

Redraws the report every `INTERVAL` until interrupted with `Ctrl-C`. The
interval is a number of seconds, optionally with an `s`, `m` or `h` suffix;
compound intervals such as `1m30s` add their parts up. When stdout is a
terminal the screen is cleared between frames, so it behaves like a clock;
combined with `--countdown`, `--percent`, `--elapsed`, `--format` or `--until`
it becomes a minimal live display.

```console
$ timeleft day --countdown --watch 1
$ timeleft --until eow --watch 1m
$ timeleft --until eow --watch 1m30s
$ timeleft --until eow --watch 60
```

Add `--count N` to stop after `N` redraws instead of waiting for `Ctrl-C`. The
last frame is drawn and then the command exits without sleeping again:

```console
$ timeleft --at 2026-11-09T12:00 --watch 5 --count 3 day
```

`--watch` needs a positive interval of at most 24 hours (86400 seconds) and
cannot be combined with `--json`. `--count` only makes sense with `--watch` and
must be at least 1. Combining `--watch` with `--at` keeps that anchor fixed, so
the output will not change between frames.

## JSON output

Without `--until`, the report is:

```json
{
  "now": "2026-11-09T12:00:00",
  "periods": [
    {
      "period": "day",
      "start": "2026-11-09T00:00:00",
      "end": "2026-11-10T00:00:00",
      "total_seconds": 86400,
      "total": "1d 00h",
      "fraction": 0.5,
      "percent": 50.0,
      "percent_left": 50.0,
      "elapsed_seconds": 43200,
      "elapsed": "12h 00m",
      "remaining_seconds": 43200,
      "remaining": "12h 00m"
    }
  ]
}
```

Durations are formatted for humans as up to two parts (`1d 00h`, `12h 00m`,
`3m 05s`, `45s`); the `*_seconds` fields are exact and best for machines.
`percent_left` is the complement of `percent`, the value `--percent-left`
would print, so scripts do not have to subtract it themselves.

## Short options

| Short | Long          |
| ----- | ------------- |
| `-j`  | `--json`      |
| `-p`  | `--plain`     |
| `-a`  | `--ascii`     |
| `-c`  | `--countdown` |
| `-e`  | `--elapsed`   |
| `-t`  | `--total`     |
| `-F`  | `--format`    |
| `-u`  | `--until`     |
| `-s`  | `--since`     |
| `-l`  | `--labels`    |
| `-n`  | `--no-color`  |
| `-w`  | `--width`     |
| `-V`  | `--version`   |
| `-h`  | `--help`      |

`--at`, `--percent`, `--percent-left`, `--precision`, `--week-start`,
`--watch`, `--count`, `--warn` and `--crit` have no short form.

## Errors and exit codes

- `0` on success, including `Ctrl-C` during `--watch` and a closed pipe
  such as `timeleft --countdown day | head -1`.
- `2` on usage errors: an unknown period, an unparseable `--at`/`--until`/
  `--since`, a
  non-positive `--width`, an invalid `--watch` interval, `--count` without
  `--watch` or below 1, `--watch` with `--json`, a malformed or empty
  `--format` template, an unknown placeholder in one, or `--labels` with
  `--format`. The message goes to stderr, prefixed with `timeleft: error:`.

## Time handling

- Times are local and naive; no timezone database is needed. ISO timestamps
  with `Z` or an explicit offset are converted to local time.
- A period is treated as fully elapsed only when it is over, so its percentage
  stays at `99.9%` until the exact end (e.g. `23:59:59` of a day).
- `--countdown`, `--percent`, `--elapsed`, `--format` and `--until` print one
  line per requested period, in the order requested.
