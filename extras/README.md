# Extras from Windows 10 Mobile

Things taken from the Lumia 950's own Windows 10 Mobile image and rebuilt for Linux on the phone, plus the tools that
read that image. This folder holds **our own code only**. Microsoft's files (the FFU, the VHD made from it, every
file extracted from it, fonts, images, DLLs) stay on `H:\RM-1104-extracted\`, outside the repo. They are not ours to
publish, and none of them goes onto the phone. `.gitignore` also refuses `*.dll`, `*.ttf`, `*.vhd`, `*.ffu` and
similar files under `extras/`.

| Path | What |
|---|---|
| `tools/ffu.py` | Reads an FFU without flashing or mounting it: headers, GPT, NTFS listings, file copies, a VHD of the disk |
| `tools/fingerkb.py` | Reads the touch keyboard's layouts out of `FingerKB.dll` |
| `keyboard/` | `lumia-osk`, the on-screen keyboard for the phone, with its boot switch, test log and desktop entries |
| `tools/emoji-table.py` | Makes the keyboard's emoji list from Unicode's `emoji-test.txt` (run by the build) |
| `tools/qt-names-check.py` | Checks that every Qt name the keyboard and the apps use exists in the image's PyQt5 (run by the build) |
| `apps/` | `lumia-browser`, `lumia-phone`, `lumia-messaging`, `lumia-people` and `lumia-glance`: our own apps laid out like the phone's Edge, Phone, Messaging, People and Glance screen; `lumia-start`, the Windows Mobile shell (Start with live tiles, all apps, the navigation bar); Photos, Music, Office, Movies & TV, Mail, Calendar and YouTube |
| `tools/appx.py` | Lists and unpacks an app package (`.appx`, `.appxbundle`): the main package, en-US and one scale |
| `tools/pri.py` | Reads an app's resources (`resources.pri`, format `mrm_pri2`): every string in en-US, and the files inside it |
| `tools/xbf.py` | Reads the string and type tables of compiled XAML (`.xbf` v2): a page's controls, names and styles |
| `tools/peres.py` | Lists and copies out the resources of a DLL or EXE (the shell's compiled UIX markup and constants) |
| `tools/uibconst.py` | Reads a compiled UIX constants file (`UIB`): every size and count of Start, for each screen |

## The RM-1104 FFU, opened up (`H:\RM-1104-extracted\`)

Source: `H:\RM-1104\RM1104_1078.0017.10586.13053.15482.02FAFD_retail_prod_signed.ffu` (read-only, never changed).

| File | What |
|---|---|
| `RM1104_Lumia950.vhd` | Dynamic VHD of the whole 17 GiB disk (38 partitions), 2.8 GB on disk; read-only attribute set |
| `MainOS\` | Every file of the MainOS partition (15,983 files, 2.5 GB). A hard-linked file is a full copy at each of its paths |
| `Data\` | Every file of the Data partition (134 files, 141 MB) |
| `MainOS-files.txt`, `Data-files.txt` | Full listings: path and size of every file |

Most of the time you don't need to mount anything: `MainOS\` and `Data\` already hold every file. For example, the
keyboard's DLLs are in `MainOS\Windows\System32\`.

**The VHD's disk and partition GUIDs are new.** The FFU's disk GUID and its MainOS and EFIESP partition GUIDs are the
same as the phone's, and `scripts\stage-payload.ps1` finds the phone by those GUIDs. With the original GUIDs, a
mounted copy could be taken for the phone. `ffu.py vhd` writes new ones and recomputes the GPT checksums
(`--keep-guids` keeps the originals; don't use it for a VHD you will mount). Everything else is the FFU's,
sector for sector.

To mount the VHD (read-only), do it while the phone is **not** in mass-storage mode, so no drive letters move. Run
this in an elevated PowerShell:

```powershell
Mount-DiskImage -ImagePath 'H:\RM-1104-extracted\RM1104_Lumia950.vhd' -Access ReadOnly
```

Dismount it the same way when done:

```powershell
Dismount-DiskImage -ImagePath 'H:\RM-1104-extracted\RM1104_Lumia950.vhd'
```

Double-clicking the VHD also mounts it read-only, because of the file's read-only attribute.

How it was made (run from Git Bash: set `MSYS_NO_PATHCONV=1`, or Git Bash rewrites `/` arguments; use
`PYTHONIOENCODING=utf-8` for listings with non-ASCII names):

```
python extras/tools/ffu.py info H:/RM-1104/RM1104_...ffu
python extras/tools/ffu.py vhd  H:/RM-1104/RM1104_...ffu H:/RM-1104-extracted/RM1104_Lumia950.vhd
python extras/tools/ffu.py get  H:/RM-1104/RM1104_...ffu MainOS / -o H:/RM-1104-extracted/MainOS
python extras/tools/ffu.py get  H:/RM-1104/RM1104_...ffu Data / -o H:/RM-1104-extracted/Data
python extras/tools/ffu.py tree H:/RM-1104/RM1104_...ffu MainOS H:/RM-1104-extracted/MainOS-files.txt
```

`ffu.py` reads NTFS itself, read-only: MFT records with fixups, extension records, every hard link, sparse runs,
LZNT1-compressed files, and modification times. It writes through `\\?\` long paths on Windows. Checks run on this
image:
- the VHD's footer, header and GPT checksums are correct;
- the partition layout matches the FFU's;
- 402 sampled blocks match the FFU's, apart from the GPT;
- the compressed servicing XML files decompress fully and parse.

The Photos, Music and Office apps are not in this FFU. They came from a second Windows 10 Mobile image, a VHDX that
an FFU had been applied to (`ffu.py` reads those too, read-only; every command but `vhd` takes one). Their packages
are unpacked to `H:\RM-1104-extracted\Apps\` (Microsoft.Windows.Photos, Microsoft.Music,
Microsoft.Office.Word, .Excel and .PowerPoint). Only facts were taken from them: layouts, sizes, colours and short
labels. None of their files is used.

Four more came as packages in the user's `winapps` folder (2026-12-28): Groove Music 10.18052.11112.0, Movies & TV
10.18041.14612.0, Mail and Calendar 16006.10325.20107.0 (appxbundles), and "YouTube Unofficial", which is myTube
2.3.5.0 by Ryken Studio (an appx). Their ARM packages are unpacked to `H:\winapps-extracted\` (Groove, MoviesTV,
MailCalendar, myTube; the readers' dumps in `re-*` beside them); nothing in them is run, and the same rule holds:
facts only. This Groove Music is newer than the FFU's 3.6.13312.0 (2015), so Music now follows it.

## On-screen keyboard (`keyboard/`)

The phone had no on-screen keyboard. `lumia-osk` is one built like the Windows 10 Mobile keyboard:

**Layout.** The en-US pages: letters, symbols 1/2 and symbols 2/2. Key positions and long-press lists are the ones
`fingerkb.py` reads from `FingerKB.dll`.

**How it behaves:**
- A callout shows the key under your finger.
- Hold a key that has accents: a strip opens; slide along it and lift to choose.
- Shift: one tap for the next letter, two quick taps for caps lock.
- Backspace repeats while held.
- Hold the space bar and slide sideways to move the caret.
- **The cursor stick:** the blue dot where z and x meet the keys below them. Put a finger on it and push it left,
  right, up or down. The caret moves that way, one step at once, then faster the further you push. Chevrons show
  on the dot's four sides; the one it moves to becomes an accent arrow from the dot. A tap on the dot just types
  the key under your finger.
- **Emoji:** the emoji key (the smiling face, where Windows 10 Mobile had it) opens a page with every emoji in
  Unicode's list (Emoji 15.1: 1,898 emoji, and 1,615 skin-tone forms):
  - a tab per group, and one for the emoji you used last;
  - slide sideways to turn the page, on into the next group;
  - hold an emoji that has skin tones to choose one;
  - `abc` goes back.
- **Dark or light:** it follows the desktop's colour scheme (Plasma), also when the scheme changes while it runs. The
  accent is the scheme's highlight colour.

**Linux addition:** a bar above the keys has Esc, Tab, Ctrl, Alt, the four arrow keys and a key that hides the
keyboard.

**Not copied:** Microsoft's symbol font (`PHONESYMBOLS.TTF`), its key images, its markup and its emoji font. The
icons are drawn in code, the labels use Noto Sans, and the emoji are Google's Noto Color Emoji.

**Show and hide it.** It starts with the desktop, hidden. Show or hide it from:
- its icon in the system tray;
- its own hide key, at the right end of the top bar;
- the "On-Screen Keyboard" menu entry, or `lumia-osk toggle`.

The keyboard never takes the focus, so keys go to the window you were typing in. While it is shown, windows make
room for it: maximized windows shrink, and it sits above the panel.

**It shows itself when you tap a text field or a terminal.** If it showed itself, it hides again when the focus
moves on to something that is not text. It does not show itself:
- after a mouse click (only a touch counts);
- while a hardware keyboard is attached, USB or Bluetooth: any input device with letter keys in
  `/proc/bus/input/devices`. The phone's own buttons have none.

The tray icon still shows it in both cases.

How it knows:
- **Focus:** AT-SPI focus events. The keyboard turns the accessibility bus on. Qt 5 apps report to it only when
  `QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1` is set, so `/etc/xdg/plasma-workspace/env/lumia-osk.sh` sets it for the
  session at login. GTK apps and Firefox report once the bus is on.
- **Touch or mouse:** XInput 2 raw events (touch begin, button press) on the keyboard's own X connection. A press
  from a direct-touch device counts as touch; XTEST presses, from `lumia-touch`'s right-click, are left out.
- **Settling:** it acts only once the focus has stayed put for 0.25 s, on where the focus ended up. Without this,
  a focus passing through a text field on its way elsewhere flashed the keyboard up for a tenth of a second
  (test boot 5: System Settings, Firefox).
- **Busy apps:** an app gets 0.5 s to answer whether the focused thing is text; after that the focus change is
  skipped. By default AT-SPI would wait up to 25 s for an app in its first 15 s, freezing the keyboard meanwhile.

Cost: every app sends its focus changes over D-Bus, and Firefox builds its accessibility tree. `autoshow = no`
turns this off, the session part from the next login.

**Settings:** `~/.config/lumia-osk.conf`, section `[keyboard]`:

| Setting | Default | What |
|---|---|---|
| `dock` | `yes` | Windows make room for the keyboard |
| `autoshow` | `yes` | Show the keyboard when a text field or terminal takes the focus after a touch |
| `feedback` | `yes` | The callout above a pressed key |
| `bar` | `yes` | The Esc/Tab/Ctrl/Alt/arrow/hide bar |
| `start` | `hidden` | `shown` shows the keyboard when the desktop starts |
| `height` | `0.58` | Height of the four key rows as a fraction of the screen width, portrait |
| `height_landscape` | `0.22` | The same in landscape |
| `theme` | `auto` | `dark` or `light`; `auto` follows the desktop's colour scheme |
| `accent` | the scheme's highlight | Colour of pressed keys, the callout, the dot and the chosen accent (e.g. `#0078d7`) |

**Boot switches** (read by `lumia-osk-boot.service`):

| Flag | Lasts | Effect |
|---|---|---|
| `D:\linux\noosk.flag` | until you delete it | The keyboard does not start |
| `D:\linux\osk.flag` | one boot | Test mode: the keyboard logs every press, and every focus change with the role and app that took it, to `D:\linux\logs\osk-*.txt` |

The test log never has the characters typed, only the kind of key (letter, digit, symbol or other) and how it was
sent.

**Touch.** Touches go through `lumia-touch`, which normally holds each touch back until the finger lifts, and turns a
long press into a right-click. Touches that start on the keyboard pass straight through. The keyboard publishes its
area in the root window's `_LUMIA_OSK_RECT` while it is shown, so it gets each press at once and times long presses
itself.

**Build.** `scripts/build-firstboot.sh` copies the files into the overlay:

| File | Goes to |
|---|---|
| `lumia-osk` | `/usr/local/bin` |
| `lumia-osk-boot`, `lumia-osk-log` | `/usr/local/sbin` |
| the unit | `/etc/systemd/system` |
| the autostart entry | `/etc/xdg/autostart` |
| the menu entry | `/usr/local/share/applications` |
| `lumia-osk-env.sh` | `/etc/xdg/plasma-workspace/env/lumia-osk.sh` |
| Noto Color Emoji, and its licence | `/usr/local/share/fonts/noto-emoji`, `/usr/local/share/doc/noto-emoji` |
| the emoji list (made by `tools/emoji-table.py`) | `/usr/local/share/lumia-osk/emoji.txt` |

**The emoji files are downloads,** cached in WSL's `/root/lumia-cache/emoji` (the user's OK, 2026-12-23). They come
from Ubuntu's archive and were checked by apt against its signed lists:

| Package | Bytes | SHA-256 | What is used |
|---|---|---|---|
| `fonts-noto-color-emoji_2.051-1build1_all.deb` | 9,967,220 | `040b1e0a…d7235` | `NotoColorEmoji.ttf`, 11,020,136 bytes (OFL) |
| `unicode-data_16.0.0-1build1_all.deb` | 9,542,900 | `65a8afe2…70449` | `emoji/emoji-test.txt`, Emoji 15.1 |

They were unpacked with `dpkg-deb -x`, which runs nothing. Without them the build warns, and the emoji page shows a
note instead. `lumia-osk-boot` runs `fc-cache` for the font at boot, so every app can use it, not just the keyboard.

The build also runs `lumia-osk --selftest`, a self-test that needs no Qt or X. It covers:
- the key logic and the cursor stick;
- the emoji page: tap, swipe, skin tones, ZWJ sequences and recent;
- the hardware-keyboard check, the auto-show decision and its settling.

The self-test can't cover the Qt side, so the build also runs `tools/qt-names-check.py`. It checks every `Class.Name`
the keyboard uses against the image's PyQt5 and fails the build if one is missing. Test boot 3 lost the keyboard to
`QEvent.ThemeChange`, which only Qt 6 has. Python errors at run time go to the keyboard's log (`error:` lines) and
don't stop it.

**Needs on the phone** (all in the Manjaro image): python3 with PyQt5, `libX11`, `libXtst`, Noto Sans and the Breeze
icon theme (`input-keyboard-virtual`); for auto-show, also `libXi`, the `Atspi-2.0` typelib and at-spi2-core (Qt
5.15.8 there honours `QT_LINUX_ACCESSIBILITY_ALWAYS_ON`).

### Where the layout data is in `FingerKB.dll`

`FingerKB.dll` is ARM Thumb-2 code with its layout tables in `.text` (see the docstring of `tools/fingerkb.py`). It
holds a directory of 3528 layout pages, named like `en-US.Default`, `en-US.DefaultSymbol1` and `en-US.EmailSymbol2`.

**Page descriptor:** a name pointer, then a pointer to an array of key-record pointers.

**Key record** (32 bytes):
- lower and upper label ids into a UTF-16 string pool;
- the Windows virtual key;
- a geometry slot: a table of left, right, top and bottom fractions;
- the key kind;
- an index into a global table of long-press alternates.

**Other resources in the DLL:** the compiled UIX/UIB markup (styles, the accent picker, key-press feedback) and
Microsoft's symbol font. Colours and size ratios are encoded in that markup and were not decoded; the keyboard's are
set by eye.

**Related files in `MainOS\Windows\System32`:**

| File | What |
|---|---|
| `InputService.dll` | Key handling, shape writing |
| `winmsipc.dll` | The input panel control |
| `CandidateWindow.dll` | The suggestion bar |
| `MTF*.dll` and the `mtf_*` packages | Dictionaries |

```
python extras/tools/fingerkb.py list H:/RM-1104-extracted/MainOS/Windows/System32/FingerKB.dll "^de-DE\."
python extras/tools/fingerkb.py show H:/RM-1104-extracted/MainOS/Windows/System32/FingerKB.dll en-US.Default
```

## Browser, Phone, Messaging and People (`apps/`)

Four apps for the phone, laid out like Windows 10 Mobile's Microsoft Edge, Phone, Messaging and People. They are our own
Qt Quick apps (PyQt5, Qt Quick Controls 2's Universal style). The Windows apps themselves can't run here: they are
ARM UWP programs, Edge is built on EdgeHTML, and Microsoft's files don't go onto the phone. What came from the FFU is
the design: each page's controls, the command bars, the sizes and the labels.

| App | Pages | Engine |
|---|---|---|
| `lumia-browser` ("Browser") | Address bar at the bottom (back, address box with progress and refresh, tabs, "..."), "..." menu with the hub icons, tabs page (cards, InPrivate, Close all tabs), hub (Favorites, Reading list, History, Downloads), new tab page ("Where to next?", top sites), find on page, Settings, Clear browsing data | Qt WebEngine 5.15 (Chromium 87) |
| `lumia-phone` ("Phone") | History and Speed dial tabs, dial pad with contact matches (also by letters), call screen (incoming, keypad tones, End call), phone book, call details | ModemManager |
| `lumia-messaging` ("Messaging") | Conversations, a conversation with bubbles and the reply box, New message ("To:"), search | ModemManager |
| `lumia-people` ("People") | Contacts (search, letter tiles and the letter grid, Select to delete several) and Groups tabs, a contact's card (Profile and History), edit page (Edit name, labels, Add more, dates), groups, Settings (filter, sort, name order, import) | vCard files |

**What doesn't work yet.** The modem and the audio don't work under Linux on this phone (`HARDWARE-STATUS.md`), so
Phone can't call and Messaging can't send or receive texts. Both show why in a strip under the header ("No modem:
ModemManager isn't running"). They use ModemManager over D-Bus (`apps/modem.py`) and should work once the modem does.
ModemManager isn't enabled in the image, and the apps don't start it. `--demo` gives a pretend line, for trying the
screens: calls "connect" after 3 s and texts are "sent" after 1 s.

**The browser** sends an Android phone's user agent by default, so sites send their mobile pages (Settings, Website
preference: Desktop version switches). InPrivate tabs use an off-the-record profile. Downloads go to `~/Downloads`.
There is no reading view. Clearing cookies and saved website data takes effect the next time the browser starts:
Qt WebEngine's QML side can't delete cookies while it runs. Chromium's sandbox stays on: the kernel has user
namespaces. Browser isn't made the default browser; choose it in System Settings if you want it.

**People** keeps its contacts as vCard files in `~/.local/share/kpeoplevcard`, the folder KDE's address book reads,
so Phone, Messaging and the desktop see the same people. It reads vCard 2.1, 3.0 and 4.0 (one card or many in a
file) and writes 3.0 or 4.0. When it saves a card it changes only the fields it shows. Every other line (photos,
accounts' own fields) stays as it was. It doesn't save over a card that another app changed while it was open.
Delete moves a card to `~/.local/share/lumia-people/deleted` instead of erasing it. Groups are the cards'
`CATEGORIES`. Email on a group writes to all of them at once (Messaging takes one person at a time). Share contact
saves `NAME.vcf` in `~/Downloads`, and Settings, Import contacts adds the cards in a `.vcf` file from there. Photos
in cards are shown; the app doesn't add or change them. Windows' What's New tab and its accounts (Outlook,
Skype, the SIM) are left out: they need online accounts.

**Data:** `~/.local/share/lumia-browser` (history.db, favorites, reading list, downloads list, open tabs, settings,
`profile/` for cookies and site data), `~/.cache/lumia-browser`, `~/.local/share/lumia-phone` (call history, speed
dial), `~/.local/share/lumia-messaging/messages.db`, `~/.local/share/lumia-people` (options, deleted cards),
`~/.cache/lumia-people` (photos taken out of cards). Contacts are the desktop's vCards in `~/.local/share/kpeoplevcard`
(KDE's address book); "Save" on the dial pad adds one there.

**Size.** The apps run at a scale of 4: 1440x2560 is 360x640 logical pixels, the size the Windows 10 Mobile layouts
were drawn for. The rest of the desktop uses 2. `~/.config/lumia-apps.conf` can change it (`[common]` or
`[lumia-browser]` and so on): `scale`, `theme` (`light`, `dark`, `auto`), `accent` (`#rrggbb`), and for the browser
`chromium_flags` (default `--enable-features=OverlayScrollbar --enable-smooth-scrolling --touch-events=enabled`) and
`sandbox = off`. Light or dark and the accent colour otherwise follow the desktop's colour scheme.

**Files.**
- `lumia_apps.py`: the shared parts: environment, `lumia` in QML, icons (Breeze, recoloured), contacts, single instance
  (a second start hands a URL or number to the running app), the test run.
- `modem.py`: the ModemManager line, and the demo line.
- `qml/Metro/`: the shared controls (command bar, page header, pivot, person picture, press feedback).
- `browser/`, `phone/`, `messaging/`, `people/`: each app's Python (its data and logic) and its QML pages.
- `system/`: desktop entries, and the test boot's files (below).

**Checks at build time.** `scripts/build-firstboot.sh` runs each app's `--selftest`: the address box's URL-or-search
rule, the user agent, history days and top sites, call grouping, dial-pad matching by letters, SMS part counting, the
message store, vCard parsing, number matching, tel:/sms: links, and People's vCard reading and writing (2.1
quoted-printable, folded lines, labels, dates, unknown lines kept, cards changed on disk, delete as a move). It also
runs `tools/qt-names-check.py` on the Python files. The QML can't be checked without Qt; the test boot does that.

**Test boot: `D:\linux\apps.flag`** (one boot; `lumia-apps-boot` deletes it). About 45 s after the desktop starts,
`lumia-apps-test` runs Phone, Messaging, People and Browser one after another with `--test-run`. Each one opens its
pages with demo data, saves a screenshot of each page and logs every QML warning, then quits. No call or text is made,
People uses made-up contacts in a temporary folder (not the real address book), and the browser shows a page of its
own, not a web site. `lumia-apps-log` copies everything to `D:\linux\logs\apps-HHMMSS\`:
`lumia-*.log` (steps, warnings, the browser's page probe: width, scale, touch, WebGL, user agent),
`lumia-*-NN-step.jpg`, `lumia-*.stderr.txt`, `runner.log` and `journal.txt`.

## Glance screen (`apps/glance/`)

`lumia-glance` shows the time, the date, the battery and your notifications while the phone is asleep, in one colour
on black, like Windows 10 Mobile's Glance screen. On the OLED panel only the lit pixels use power.

**What came from the FFU.** Glance on the phone is three parts:
- `glancescreen.appx`: the settings app. Its strings give the options: Mode (Off, 30 seconds, 15 minutes, Always on),
  "Always show glance screen when charging", Content (Date, Notification icons, Detailed app status: Off, Title only,
  Detailed), and Night mode (Off, Red, Green, Blue, Hide glance screen) with a start and an end time.
- `NlpmService.dll`: the service that draws the glance into the panel's own memory. Its strings give the layout (the
  clock, a row of status icons, an app's details, a row of notification icons) and the behaviour (the proximity
  sensor turns it off, a tap wakes the phone, the picture moves a little to save the panel).
- `HKLM\Software\OEM\Nokia\lpm`: the defaults (glance off after 30 s on battery; double-tap to wake).

No Microsoft file is used. The Windows service used the panel's low-power mode; this one doesn't (see below).

**How it works.** It starts with the desktop (`/etc/xdg/autostart/lumia-glance.desktop`) and stays in the background
without a window. When the screen would go off, the glance comes up instead:
- **Power button** while the screen is on: `lumia-powerkey` asks `lumia-glance` first (a `power` line on
  `$XDG_RUNTIME_DIR/lumia-glance/ctl`). If it doesn't answer within 2 s, the power button switches the screen off as
  before.
- **Idle:** when Plasma switches the screen off (System Settings, Power Management), `lumia-glance` turns it back on
  at low brightness and shows the glance.

The glance is a black window above everything at 16% brightness (8% in night mode). It moves a few pixels every
minute so no pixel stays lit in one place. It ends when the time chosen in Mode runs out, and then the screen goes off.
A double tap or the power button wakes the phone. While the glance shows, Plasma's screen-off timer is held
(PowerDevil's inhibition), the screen doesn't rotate (`lumia-rotate`), and touches go only to the glance window.

**Notifications** are the desktop's own. `lumia-glance` listens on the session bus (`dbus-monitor`) to the
notifications that apps send to Plasma and to Plasma's "closed" signals. It doesn't replace Plasma's notifications
or change them. A notification shows on the glance if it came while the phone was put away (no touch or key for
20 s) and you haven't closed it in Plasma. The glance shows one icon per app with a count, and the newest
notification's app, title and text. The text is hidden when Detailed app status is Title only. All of them are cleared
15 s after you wake the phone and use it. Transient notifications (volume, brightness) aren't shown.

**Settings:** the app menu, Settings, Glance screen (`lumia-glance --settings`), saved in
`~/.local/share/lumia-glance/settings.json`: Mode, charging, Date, Notification icons, Detailed app status, Night
mode and its times, and Double-tap to wake. Defaults: 15 minutes, date, icons, detailed, night mode off.

Night mode Red, Green or Blue dims the glance and draws it in that colour during the set time. Hide glance screen
switches the screen off as before. Night mode overrides "when charging". A change applies to the background glance
at once.

**Log:** `~/.cache/lumia-glance/glance.log` (each glance: why it came, when it ended; notifications as app and length,
never their text; D-Bus failures, once each).

**Boot switch: `D:\linux\noglance.flag`** (stays until deleted). `lumia-apps-boot` makes `/run/lumia-apps/noglance`;
`lumia-glance` then doesn't start, and the power button and Plasma work as before.

**Not done: the panel's low-power mode.** On Windows, the panel draws the glance from its own memory in 8 colours
while the phone's display engine sleeps. Under Linux the whole display chain stays on while the glance shows, so it
uses more power than on Windows. The panel driver would need the panel's idle-mode commands, which need hardware
tests first.

**Tests:** `--selftest` (run by the build) checks the D-Bus message reader on made-up messages in both byte orders
and in small pieces, notification grouping, replacement and closing, the settings and night times, and the battery
and screen readers. The test boot (`apps.flag`) also runs `lumia-glance --test-run`. It shows the settings and the
glance with made-up notifications and saves screenshots. It also sends one real notification through Plasma, checks
that the glance received it, closes it and checks that it's gone. `glance-background.log` in the logs folder is the
background glance's own log.

### How the apps were read from the FFU

The packages are in `MainOS\PROGRAMS\CommonFiles\Xaps\`: `MicrosoftEdge.appx`, `Comms.Apps.Calls.appxbundle` (Phone),
`Comms.Apps.Messaging.appxbundle` and `Comms.Apps.People.appxbundle`. `tools/appx.py extract` unpacked them to
`H:\RM-1104-extracted\Apps\`. A bundle holds the main package plus language and scale packages; the tool takes the
main one, en-US and the largest scale.

Each package's `resources.pri` holds its strings and, in Phone, Messaging and People, its compiled XAML pages.
`tools/pri.py` reads the `mrm_pri2` format:
- the name tree (`[mrm_hschemaex]`);
- the qualifier sets, to pick the en-US value (`[mrm_decn_info]`);
- the resource map (`[mrm_res_map2_]`), including its large table, needed when there are more than 65535 values (Edge);
- the data items (`[mrm_dataitem]`).

The docstring has the layouts. The strings are in `Apps\<app>\pri-strings.txt`, and the embedded `.xbf` files in
`pri-files\`.

`tools/xbf.py` reads a compiled XAML file's string, type and property tables. That is enough to see which controls,
styles and names a page has (for example Edge's `SmallScreenPage`: the address box, the travel bar, the tab button,
the hub's frame buttons). It does not decode the node stream, so exact positions came from the style names and sizes
in the tables, and by eye.

The apps use the short labels the Windows apps used (Favorites, Speed dial, Type a message), and their own wording
for longer hints.

## Start: the Windows Mobile shell (`apps/start/`)

`lumia-start` makes the phone start like a Windows 10 Mobile phone. After the boot, the first thing on screen is
Start: live tiles, all apps one swipe to the left, Back, Start and Search along the bottom, and the status bar along
the top, which the Action Center pulls down from. Manjaro and KDE Plasma stay underneath: power management, networking,
the keyboard and every app run as before. The shell shows the notifications itself, and Plasma's desktop is stopped
while the shell is in front. A Desktop tile shows the Plasma desktop with every app still running, and "Start screen"
in the application menu brings Start back.

**What came from the FFU.** These came from files in `H:\RM-1104-extracted\` (`tools/peres.py` unpacked the DLLs'
resources to `H:\RM-1104-extracted\Shell\`; `tools/uibconst.py` read the constants):
- `Windows\System32\Layouts\DefaultLayouts.xml`, the default Start layout (US, single SIM, 6 columns):
  - small tiles for Phone and Messaging; medium tiles for Calendar, Mail, People, Edge, Photos, Store, Music and
    Video; Cortana and Weather wide;
  - a folder holding Alarms, Calculator, File Explorer, OneDrive and Settings;
  - small Office tiles.
  - Tile sizes are 1x1, 2x2, 4x2 and 4x4 cells.
- `startmenu.dll`, Start and the app list as compiled UIX markup:
  - the pages STARTPAGE and APPLICATIONSPAGE;
  - the grid, its drag and drop, and the jump list;
  - the live tile templates (MetroCount, Calendar, People, Flip, Cycle, MusicVideo, Folder and more).
- `StartAssets1440x2560.dll` and `UIXMobileAssets1440x2560.dll`, the constants for each screen size. The 1080x1920s20
  values, divided by 3, give the sizes used here (360x640 logical pixels at scale 4):
  - 6 cells per row on a large phone;
  - app list: icons 39, names 15, left padding 17, 13 between icon and name, 3 apps under "Recently added";
  - jump list: 72 px letter tiles with a 27 px font;
  - live tiles: a 25 px count and 8 px tile margins.
- The tile art at 1440x2560: small 147 px, medium 314, wide 648, so tiles are 20 px (5 here) apart.
- `ShellChrome.dll`, the system chrome:
  - the navigation bar: Back, Start, Search; Back held opens the task switcher;
  - the status bar;
  - the task switcher's cards with a close button.

No Microsoft file is used. The glyphs come from the Breeze icon theme, or are our own drawing (Start's four squares,
the battery). There is no Microsoft font, picture or code.

**How it fits into Plasma.**
- **Session.** SDDM logs into "Windows Mobile shell (Plasma X11)" (`/usr/share/xsessions/lumia-start.desktop`). This
  is Plasma with `DESKTOP_SESSION=lumia-start`. `/etc/sddm.conf.d/zzz-lumia-start.conf` makes it the autologin session
  and overrides `zz-lumia.conf`. The desktop's autostart runs `lumia-start --session`, which starts the shell only in
  that session. It starts the shell again after a crash, up to 3 times in 5 minutes; after that the desktop stays
  plain Plasma. "Plasma (X11)" is still a choice at the login screen.
- **Start** is a normal window, maximized, kept out of the task bar. Apps open over it, and the Start button brings
  it back.
- **The navigation bar** is a dock window along the bottom, kept above other windows and never focused. Its strut
  covers Plasma's panel, so maximized apps end above it. The keyboard opens above it.
  - **Back** sends the Back key (XF86Back) to the app in front. Firefox, Dolphin and other KDE apps go back. In Start,
    it closes what is open (the jump list, the search, the app list, editing).
  - **Back held** opens the task switcher. It shows a card per open window, newest first: tap to switch, × to close.
  - **Start**: from an app, Start as you left it; in Start, the top of the tiles.
  - **Search** opens all apps with the search box.
- **Apps** are the desktop's own menu entries: `~/.local/share/applications` and the `applications` folders of
  `$XDG_DATA_DIRS`.
  - It follows the Desktop Entry rules: NoDisplay, Hidden, OnlyShowIn and NotShowIn for KDE, TryExec. It uses the
    name in your language and the theme icon.
  - The list is read again when those folders change, so apps that pamac installs or removes appear or go by
    themselves. New apps show under "Recently added" for 14 days.
  - An app starts in its own systemd scope (as Plasma starts apps), with the session's environment. It keeps running
    if the shell stops.
  - A tile of an app that already has a window brings that window up.
- **The Desktop tile** hides Start and the bar. Plasma's desktop and panel are there, with every app still running.
  Come back with "Start screen" in the application menu (or `lumia-start` in a terminal).

**Tiles.**
- **Sizes and layout.** Tiles are small, medium, wide or large. They are placed in order, each at the first free
  place, 6 cells across (8 with "Show more tiles": hold an empty place on Start). In landscape there are more
  columns and the tiles keep their size.
- **Editing.** Hold a tile to edit:
  - the selected tile gets an unpin button (top right) and a resize button (bottom right: medium, small, wide,
    large);
  - drag it to move it;
  - tap another tile to select it, and tap an empty place, Back or Start to finish.
  - "Pin to Start" is on a hold in all apps.
  - The layout is kept in `~/.local/share/lumia-start/tiles.json`.
- **Live tiles**, read every 30 s while Start is in front; they move only then:

| Tile | Template | Shows |
|---|---|---|
| Phone | MetroCount | Missed calls since Phone was last opened from Start (`lumia-phone`'s call history) |
| Messaging | MetroCount, Flip | Unread messages; on medium and wide tiles the newest one slides up now and then |
| People | People | A mosaic of your contacts' initials, one changing every 3 s |
| Calendar (`lumia-calendar`, KOrganizer, Kalendar, or the clock settings) | Calendar | Today's day and date; on medium and larger tiles, the next event from `lumia-calendar` (its title, place and time) |
| Mail (`lumia-mail`) | MetroCount, Flip | Unread mail in the inboxes; on medium and wide tiles the newest unread one (sender and subject) slides up now and then |
| Photos (`lumia-photos`, or Gwenview) | Cycle | The newest pictures in `~/Pictures`, one after another |
| Browser (`lumia-browser`) | Flip | The last page you visited (title and site) |
| Desktop | | Shows the Plasma desktop |

- **Default layout.** The first start maps the FFU's layout to the apps here and leaves out what isn't installed:
  - Phone, Messaging, Terminal and Files small;
  - Calendar (`lumia-calendar`), Mail (`lumia-mail`, or Glance), People medium;
  - Desktop wide, where Cortana was;
  - Browser, Photos (`lumia-photos`), Store (pamac), Music (`lumia-music`), Video (`lumia-video`) and Settings
    medium;
  - Calculator, Documents (`lumia-word`), Kate, Presentations (`lumia-powerpoint`) and Spreadsheets
    (`lumia-excel`) small. Where these apps aren't installed, Okular and Spectacle take the Word and PowerPoint
    places, as before.
- **New apps take their places once.** When one of our apps for a place in that layout is installed after the
  layout was saved (Calendar, Mail and Video came on 2026-12-28), the tile that stood in for it becomes that app,
  keeping its size and place: the clock settings for Calendar, Glance for Mail. It happens once (`tiles.json`
  keeps an `adopted` list). Nothing is added: a place with no stand-in pinned stays empty (pin Calendar or Movies &
  TV from All apps), and Firefox, which stood in for Video before, stays Firefox.

**Startup.** Start settings > Startup > "Start screen when the phone starts" (on by default) says whether the phone
starts on Start or on Plasma's desktop; it takes effect at the next start. With it off, "Start screen" in
Plasma's menu opens Start, and holding that entry offers "Open at startup" and "Don't open at startup"
(`lumia-start startup on|off`; a notification says which). It is kept in `~/.local/share/lumia-start/settings.json`
("startAtStartup"), so a new overlay does not reset it.

**Loading.** From the tap on a tile or in the app list until the app's window is up, Start shows what the phone
shows (ShellChrome.dll's LoadingResumingOverlay):
- An app with a splash screen in its manifest shows its colour and its logo (here its tile's glyph): Documents
  #2B579A, Spreadsheets #217346, Presentations #D24726, the Browser #0078D7 (Edge's), from the FFU's
  AppxManifest.xml files.
- The phone's own apps have no splash screen ("transparent"): the theme's background, then, after 300 ms,
  "Loading..." under the moving dots (ShellFrameRes.dll.mui; the overlay's states in ShellChrome.dll). The dots
  show over a splash colour too, which the phone does not do, so a slow app still shows it is coming.
- It goes when a new window appears (300 ms later), on Start, Back or Search, or after 20 s without a window. The
  shell's log says how long each app took: "launch lumia-music: its window after 2.31 s".

**Background and see-through tiles.** Hold an empty place on Start (the black space after the last tiles, not
a tile) and choose "Start settings". The page is laid out like the phone's Settings > Personalization > Start,
and its words are the phone's:
- **Background:** None, Tile picture or Full screen picture.
  - **Tile picture:** the picture shows through the tiles only, as one picture behind all of them that moves a
    little more slowly than the tiles when you scroll.
  - **Full screen picture:** the picture fills the screen behind Start. The tiles are the accent colour, and you can
    see through them by the "Tile transparency" slider (0-100, default 60). The app list darkens over it (alpha
    191 of 255, the value in the FFU's registry).
- **Choose photo:** "My pictures" (the newest in `~/Pictures` and `~/DCIM`) or "Sample images" (the desktop's
  wallpapers).
  - The picture is copied to `~/.local/share/lumia-start/`: only the middle part Start shows (1440x2650, the
    screen and the parallax's room), turned as its EXIF says, so the original can go. The copy is made in a
    worker thread, with a spinner on the settings page: a 5120x2880 PNG wallpaper takes about 4.4 s on the phone,
    and Start used to stand still for that long.
  - The picker's thumbnails are made the same way, the first time a picture shows, and kept in
    `~/.cache/lumia-start/thumbs` (the newest 800).
  - `lumia-start background PICTURE` sets it from a terminal or another app (Photos' "Set as Start background").
- From the FFU: PersonalizationSettingsHandlers.dll (the settings: BackgroundMode, the image picker, the
  transparency slider, "Show more tiles"), the strings in Windows.UI.SettingsHandlers-nt.pri, ShellFrameRes.dll.mui
  ("Choose a photo to set as your background"), and the SOFTWARE hive's `Shell\Start` values
  (FullBleedBackgroundAlpha 102, AllAppsListBackgroundShadingAlpha 191).

**All apps.**
- A search box searches names, generic names, keywords and categories. Enter starts the first match.
- "Recently added" shows the newest 3, with Expand and Clear.
- Then every app under its letter. Tap a letter for the jump list (4 across), and tap a letter there to go to it.

**The Action Center and notifications.**
- **The status bar** runs along the top in every app (a dock with a strut, like the navigation bar). Pull a finger
  down from it and the Action Center comes down with it, as on the phone (ShellChrome's slide-down panel):
  - a short pull stops at the quick row: the first 4 quick actions and the handle;
  - a long pull opens it to the navigation bar: the date, the quick actions (Expand shows them all), your
    notifications by app, and Clear all;
  - the handle at the bottom drags it; Back, Start, or a tap below it closes it. A tap on the status bar opens it.
- **Quick actions.** These come from the FFU's quick action list, in its order, and only the ones the phone can do:

  | Quick action | Tap | Hold opens |
  |---|---|---|
  | All settings | System Settings | System Settings |
  | Wi-Fi | Wi-Fi on or off (NetworkManager); shows the network's name | Connections |
  | Bluetooth | The adapter on or off (BlueZ) | Bluetooth |
  | Brightness | 25, 50, 75, 100 % in turn (PowerDevil) | Energy saving |
  | Airplane mode | All radios off; off again restores what was on | Connections |
  | Rotation lock | The screen stops turning with the phone | Display |
  | Quiet hours | No toasts (notifications still go to the Action Center) | Notifications |

  Left out: Location, VPN, Mobile hotspot, Cellular, Camera, Flashlight and Battery saver (no driver, or nothing
  to switch on this phone), and Connect, Project and Note.
- **Notifications.** The shell is the desktop's notification server (`org.freedesktop.Notifications`), in place of
  Plasma's:
  - a new notification shows as a toast at the top for 6 seconds: tap to open it, flick it right or up to put it
    away (it stays in the Action Center);
  - in the Action Center: tap to open (the app's action, or the app), swipe right to dismiss;
  - an app's own timeout, or a "transient" notification, removes it by itself;
  - Glance shows the same notifications.
- **Plasma's desktop is off while the shell is in front.** This makes the shell smoother and frees about 540 MB.
  - **What stops:** Plasma's desktop and panel (`plasmashell`), its tray helpers (`xembedsniproxy`,
    `gmenudbusmenuproxy`) and the tray-only apps (firewall applet, matray, pamac tray).
  - **When:** 20 s after the boot's Start, and 2 s after coming back from the desktop.
  - **What keeps running:** KWin, power management, networking, the keyboard and every app.
  - **The Desktop tile** starts Plasma's desktop again. It shows "Starting the desktop…" until the desktop is up.
  - **If the notification service doesn't come to the shell within 10 s,** Plasma's desktop starts again and stays.
  - **If the shell gives up after crashes,** Plasma's desktop starts again.
  - To keep Plasma running, set `"plasmaOff": false` in `~/.local/share/lumia-start/settings.json`.
- **Portrait only.** Start, the Action Center and the task switcher stay upright, as Start did on Windows 10 Mobile
  phones. When you come back to Start from an app held sideways, the screen turns upright. Apps still turn with the
  phone.
- **What came from the FFU for this:**
  - **ShellChrome.dll:** the Action Center's markup. Its states (closed, "quick", maximized), the handle, the
    "squish" of the panel, and the pinned and expanded quick actions.
  - **The toasts:** the dismiss threshold and the flick away.
  - **NocenterCm.dll:** the notification list. Groups by app, the dismisser, "Clear all", "No notifications".
  - **QuickActionsDataModel.dll and the registry's `ActionCenter\Quick Actions\All`** (read with a small hive
    reader): the quick actions, their titles and types.
  - **What wasn't found:** the sizes. They aren't in the constants files as Start's were, so they're our own.
- **System services:** `lumia-rotate` keeps the screen upright while
  `/run/user/UID/lumia-start/upright` exists, and makes no turns while `.../rotation-lock` exists.
  `lumia-rotate` and `lumia-powerkey` find the session through `kwin_x11` while `.../plasma-off` exists.

**Switch, files and tests.**

| Flag | Lasts | Effect |
|---|---|---|
| `D:\linux\nostart.flag` | until you delete it | The shell does not start; the session is plain Plasma (Start settings > Startup does the same from the phone) |
| `D:\linux\apps.flag` | one boot | The apps' test run (as for the other apps); with the shell running, it also checks itself first (below) |

| File | Goes to |
|---|---|
| `start/lumia-start`, `start/qml/` | `/usr/local/lib/lumia-apps/start/`, with `/usr/local/bin/lumia-start` |
| `system/lumia-start.xsession.desktop` | `/usr/share/xsessions/lumia-start.desktop` |
| `system/zzz-lumia-start.conf` | `/etc/sddm.conf.d/` |
| `system/lumia-start-autostart.desktop` | `/etc/xdg/autostart/lumia-start.desktop` |
| `system/lumia-start.desktop` (the menu entry "Start screen") | `/usr/local/share/applications/` |

- `lumia-start --selftest`: the logic without Qt. It covers desktop entries, the menu rules, Exec lines, search,
  letters, "Recently added", the tile packing, the default layout, the live tile readers, matching windows to apps,
  the notification list (replace, transient, groups), the quick actions' readings and the Plasma units it stops.
  The build runs it.
- `lumia-start --test-run`: one window with Start, the bar, the switcher, a toast and the Action Center. It uses the
  phone's real apps, demo live data and notifications, and an in-memory layout, and launches nothing. On an
  `apps.flag` boot it saves a screenshot of each step.
- `lumia-start check`: on an `apps.flag` boot, before the test runs, the running shell goes through:
  - Start;
  - a real notification (`notify-send`, as a toast);
  - the Action Center;
  - all apps and the switcher;
  - the desktop (starting Plasma's desktop again) and back.

  At each step it logs its windows' types, states and struts, the work area, whether Plasma's desktop runs, the
  notification service and the markers. It also saves a screenshot of the whole screen.

**Not yet:** choosing which quick actions are pinned, quick replies in toasts, the volume flyout (no sound card yet),
pictures of the windows in the task switcher, a music tile, tile folders, and live counts for other apps'
notifications.

## Photos (`apps/photos/`)

`lumia-photos` shows the pictures and videos in `~/Pictures` and `~/DCIM`, laid out like Windows 10 Mobile's Photos
app. It is always dark, as the phone's was.

**Pages.** A dark grey strip holds COLLECTION, ALBUMS and FOLDERS; swipe or tap to change.
- **Collection:** every picture, newest first, by month, in justified rows. Each row is as wide as the screen, with
  its pictures cropped to fill it, as the phone's "Riverflow" layout did. A tap on a month heading lists the months
  to jump to. Select puts check boxes on the pictures; Delete then asks first ("These items will be deleted.").
- **Albums:** each folder of pictures, as a stack of three rectangles under its cover, with its name and count.
- **Folders:** the folders that hold pictures, with where they are; a tap shows that folder's pictures.

**The viewer.** Swipe between pictures; pinch or double-tap to zoom; a tap shows or hides the bar.
- The bar has Rotate, Delete and File info. "..." adds Slide show, Rotate left, Set as lock screen, Set as Start
  background, and Open with.
- File info shows the file name, date (taken, from EXIF), size, dimensions, device (camera make and model) and
  location.
- Slide show shows each picture for 4 s, with a 0.5 s cross-fade.

**What happens to files.**
- **Delete** moves the file to the desktop's wastebasket (the freedesktop Trash, so Dolphin can restore it).
- **Rotate** on a JPEG changes only its EXIF orientation: 2 bytes are rewritten and the picture is not
  recompressed. Other formats are turned and saved again.
- **Set as lock screen** writes the picture into KDE's screen locker settings (`kscreenlockerrc`).
- **Set as Start background** runs `lumia-start background`.
- Videos open in the desktop's player (`xdg-open`).

The scan runs in the background and is kept in `~/.local/share/lumia-photos/scan.json`. New files show up by
themselves (a folder watch).

**From the FFU:** the app's compiled XAML pages, read with `tools/xbf.py`, gave the pivot, the riverflow rows and
their margins, the selection border and check box, the album stack's colours, the viewer's bar, the file info
fields, the slide show's fade, the colours and the empty-state texts. Its strings came from `resources.pri`. Left out:
OneDrive, editing, sharing, people tagging and the camera roll's cloud parts.

## Music (`apps/music/`)

`lumia-music` plays the songs in `~/Music` (MP3, FLAC, Ogg, Opus, M4A, WAV and more). It is laid out like Groove
Music 10.18 (2018) for Windows 10 Mobile, the newest Groove for the phone; the FFU has 3.6 (2015).

**How it works.**
- The tags are read with `ffprobe`, once per file, and kept in `~/.local/share/lumia-music/library.json`.
- One `mpv` plays in the background, driven over its JSON socket. It tries PipeWire, then PulseAudio, then ALSA, and
  falls back to no sound, so the app works before the phone has a sound card.
- Album art: a `cover.jpg` or `folder.jpg` beside the songs, otherwise the picture inside the file (written out by
  ffmpeg to `~/.cache/lumia-music/art/`).
- The play queue, shuffle, repeat, the place in the song, the equalizer and the Mode are kept in `state.json`; the
  playlists in `playlists.json`; Recent plays in `recent.json` (all in `~/.local/share/lumia-music/`).
- The equalizer is ffmpeg's `equalizer` filter in mpv, one per band (80, 300, 1000, 3500 and 10000 Hz, -6 to +6 dB).
  The band centres and the presets' gains are ours.

**Pages.**
- **The menu** (top left, or a swipe in from the left edge) opens the navigation pane: My music, Recent plays, Now
  playing, then Playlists with a "+" (New playlist) and the playlists under it, and Settings at the bottom.
  **Search** is the button at the top right.
- **My music:** Songs, Artists and Albums along the top.
  - "Sort by:" (A to Z, Date added, Artist, Album; Albums also Release year); a tap changes it;
  - Shuffle all (N);
  - A to Z lists have letter headings, and a tap on one shows the letters to jump to.
- **An album:** its art, "by" the artist, Play, Shuffle, Add to, and its tracks. **An artist:** Play, Shuffle, their
  albums and songs.
- **Recent plays:** the albums, artists and playlists played lately, newest first. A long press: Play, Remove from
  Recent.
- **Playlists:** New playlist, then the playlists. **A playlist:** Play, Shuffle, Rename, Delete, and its songs.
- **Now playing:** the album art behind, darkened, and the art at 240 px in the middle; the title, the artist and
  album, the seek bar, and Previous, Play/Pause, Next, Shuffle, Repeat (off, all, one) and More (Save as a
  playlist, Clear Now playing, Show album, Show artist). The chevron shows the list: the art moves to the top left
  at 78 px and the songs fill the page.
- **The bar at the bottom**, while a song plays: the title and artist, Previous, Play/Pause, Next and "...", and the
  song's progress under them. A tap opens Now playing.
- **A long press** on a song: Play, Play next, Add to (Now playing, New playlist or a playlist; a song already in
  the playlist asks first), Show album, Show artist; in a playlist also Delete from playlist; in Now playing's list
  also Remove.
- **Settings:** Music on this phone (Look again), Playback: Equalizer (Presets: Flat, Treble boost, Bass boost,
  Headphones, Laptop, Portable speakers, Home stereo, TV, Car, Custom; five sliders, LOW to HIGH), Mode (Light,
  Dark, Use system setting) and About.

**From the package:** Groove Music 10.18 (Microsoft.ZuneMusic, ARM) gave, from its compiled XAML, its strings and
its code: the pane's items and their order (built in code), My music's top nav, the Now playing layouts (the 240 px
and 78 px art, the transport's order, the More button), the bar, Recent plays, the playlist pages and dialogs, the
equalizer's presets and bands, the menus, the empty-state texts, colours and sizes. The first version followed
3.6 from the FFU (Albums, Artists and Songs in the pane, no playlists). Left out: Groove Music Pass, the Store,
OneDrive, radio, the Spotify link, Downloads, Edit info and the blur (our Qt has none here).

## Documents, Spreadsheets and Presentations (`apps/office/`)

`lumia-word`, `lumia-excel` and `lumia-powerpoint` open, edit and make Word, Excel and PowerPoint files (.docx,
.xlsx and .pptx). They are laid out like Windows 10 Mobile's Office Mobile apps, and they are one program,
`lumia-office`, which reads which app to be from its name. The files are read and written by `office_files.py`,
with Python's own zip and XML modules; no LibreOffice is needed.

**The start page.**
- The app's colour band, then Recent (grouped Today, Yesterday, This Week, Last Week, Older; a long press removes a
  file from the list), Browse (the files in Documents and Downloads) and New ("Blank document" and so on).
- New files are named Document1, Book1, Presentation1 and so on, and are saved to `~/Documents`.

**Editing.** The file's name is on top (a tap: Save as) with "(unsaved)" while it has changes. Back with changes asks
"Want to save your changes to ...?". The bottom bar has Ribbon, the app's own commands and Save. Ribbon opens the
phone's command sheet, with its tab chosen from a drop-down at its top.
- **Documents:** the text wraps to the screen, as the phone's Mobile View did. Home has font size, Bold, Italic,
  Underline, font colour, Bullets, Numbering, the indents, the alignments, and the styles (Normal, Heading 1-3).
  View has the word count. The bar adds Undo and Redo.
- **Spreadsheets:**
  - the formula bar: fx, the cell's name, the entry, and Cancel and Enter while typing;
  - the grid, with its column letters and row numbers;
  - the sheet tabs, with Add Sheet (a long press renames a sheet);
  - Home: AutoSum (Sum, Average, Count Numbers, Max, Min) and Clear; Formulas starts a function.
  - Formulas are calculated here: about 50 functions, with Excel's operator order, ranges, other sheets and errors.
- **Presentations:**
  - the slide, "Slide 1 of 5", and the thumbnail strip with Add slide;
  - a double tap edits a text ("Double tap to add title" on an empty placeholder);
  - Home: New, Delete, Move Earlier and Move Later; Slide Show from the beginning or from this slide.
  - The slide show turns the slides to fill the upright screen. Swipe or tap to go on.

**What is kept when saving.** Changed parts are rewritten and everything else in the file is copied as it was.
- **Documents:** pictures, tables, fields and the like show as grey lines ("[table] ...") and are written back as
  they were. Paragraph and run formatting is written as the difference from the paragraph's style.
- **Spreadsheets:** cell styles and everything else stay. Excel recalculates the workbook when it next opens it.
- **Presentations:** shapes keep their places, layouts and masters. Charts and tables show as boxes and are kept.

**From the FFU:**
- the AppxManifest colours (Word #2B579A, Excel #217346, PowerPoint #D24726) and the light theme;
- the labels, read from the Office string tables (their own compressed format, decoded read-only): the start page
  (Recent, Browse, New, the date groups, "You have no recent documents."), the ribbon's tabs and commands, Excel's
  formula bar and sheet tabs, PowerPoint's placeholders and slide show texts, and the save texts;
- the pages' structure: the shared "docsui" and "Silhouette" XAML.

Left out: OneDrive, sharing, comments, track changes, Draw and Design, charts and pictures as editable objects.
The app names are plain words; the program names say which file types they open.

**Files and tests.**

| File | Goes to |
|---|---|
| `photos/lumia-photos`, `photos/photos_lib.py`, `photos/qml/` | `/usr/local/lib/lumia-apps/photos/`, with `/usr/local/bin/lumia-photos` |
| `music/lumia-music`, `music/music_lib.py`, `music/qml/` | `/usr/local/lib/lumia-apps/music/`, with `/usr/local/bin/lumia-music` |
| `office/lumia-office`, `office/office_files.py`, `office/qml/` | `/usr/local/lib/lumia-apps/office/`, with `lumia-word`, `lumia-excel` and `lumia-powerpoint` in `/usr/local/bin` |
| `system/lumia-photos.desktop`, `lumia-music.desktop`, `lumia-word.desktop`, `lumia-excel.desktop`, `lumia-powerpoint.desktop` | `/usr/local/share/applications/` |

- `--selftest` (each program) tests the logic without Qt, and the build runs it:
  - Photos: EXIF dates and orientation, the 2-byte rotate, the justified rows, months, folders, the wastebasket;
  - Music: tags from ffprobe's output, sorting, albums and artists, the queue with shuffle and repeat, playlists,
    Recent plays and the equalizer's filter;
  - Office: Word, Excel and PowerPoint files made, edited, saved and read back. That covers formulas, shared
    formulas, a sheet rename that updates references, and lists and styles in Word.
- `--test-run` goes through every page on made-up files in a temporary folder, saving a screenshot of each on an
  `apps.flag` boot: pictures drawn with Qt; songs, which are 8-second tones made by ffmpeg and played silently; and a
  .docx, .xlsx and .pptx. `--demo` opens the same files to try by hand.

## Movies & TV (`apps/video/`)

`lumia-video` plays your own videos (MP4, MKV, MOV, AVI, WMV, WebM, 3GP, MPEG and the other types Movies & TV
opens), laid out like Windows 10 Mobile's Movies & TV.

**How it works.**
- It looks in `~/Videos` first, then the camera folders that exist (`~/DCIM`, `~/Pictures/Camera Roll`). Settings,
  "Choose where we look for videos", adds or removes folders. Videos on a memory card or USB stick (`/run/media/USER/`)
  show under Removable storage.
- Each file's length and size are read with `ffprobe` once and kept in `~/.local/share/lumia-video/library.json`.
  Thumbnails are made by ffmpeg, one at a time, into `~/.cache/lumia-video/thumbs/`.
- One `mpv` plays the video, driven over its JSON socket. It draws into a window of the app's own, placed over the
  video's part of the player page (`--wid`). The page's controls sit outside that part, so the video and the controls
  never cover each other. It tries the GPU first (`--vo=gpu`), then plain X11; there's no hardware decoding.
  Sound tries PipeWire, then PulseAudio, then ALSA, then none.
- The place in each video is kept. A video stopped part way asks "Resume" or "Restart" next time; a place under
  10 s, or in the last 10 s, starts from the top.
- Delete moves the file to the Trash, where Dolphin can bring it back.

**Pages.**
- **Personal:** two sections, Videos and Removable storage.
  - "Sort by:" Date added, A to Z or Most recent (last watched).
  - The breadcrumb ("All folders" > folder > ...) goes back up. A tap on "All folders" switches to "All videos",
    every video in one list.
  - Folders come first, as tiles: up to four of their thumbnails, the name and "N items". Then the videos, two to
    a row: the thumbnail with the watched part along its bottom, the title and the length.
  - A long press on a video: Play, Delete.
- **Search** (top right) finds videos by name.
- **The player** is full screen. It has the title on top and, at the bottom, the seek bar with the times. Under that:
  - left: Volume (mute and a slider) and "Subtitles and audio" (the file's subtitle and audio tracks);
  - centre: Skip back 10 s, Play/Pause, Skip forward 30 s;
  - right: "..." with Zoom to fill, Repeat and Autoplay (the next video in the list).
  A tap on the video shows or hides the controls; they hide on their own after 5 s. In landscape the video fills
  the screen while the controls are hidden.

**From the package** (Movies & TV 10.18041.14612.0, W10M ARM, from `winapps`): its compiled XAML and resource strings
gave the top navigation (48 px, the 24 px title over a 4 px accent pipe), the Personal sections, the sort names, the
breadcrumb, the folder and video tiles (collage, grey #626262 name box, 6 px progress bar), and the player's layout:
control panel at least 120 px with no background, the 30 px seek bar in the accent's lighter shade, the buttons and
the More options. It also gave the Resume/Restart choice, the error and empty-state texts, and the delete dialog.
Left out: Explore, Purchased and the Store, downloads, the account, Cast, picture in picture, 360° video, editing,
media servers and the cloud filter.

## Mail (`apps/mail/`)

`lumia-mail` reads and sends email over IMAP and SMTP, laid out like Windows 10 Mobile's Outlook Mail. It opens
`mailto:` links (`lumia-mail.desktop` handles `x-scheme-handler/mailto`).

**Accounts.**
- Add an account offers Outlook.com, Google, Yahoo! Mail, iCloud, Other account and Advanced setup. The first four fill
  in their servers; Other account guesses `imap.DOMAIN` and `smtp.DOMAIN`. Advanced setup asks for everything: user
  name, incoming server (`host:port`), outgoing server, whether sending needs a sign-in (the same one or its own),
  and SSL for each. The app signs in to both servers before it keeps the account, then shows "All done!".
- Passwords: an app password for Google, Yahoo! and iCloud (their hint says so). Outlook.com may refuse plain
  passwords now that Microsoft wants OAuth, which this app doesn't do.
- Where passwords go: the desktop's wallet over the Secret Service (`secret-tool`, which KWallet serves) when its
  default collection is already unlocked, so nothing pops up. Otherwise `~/.local/share/lumia-mail/secrets.json`,
  readable only by you (0600). Settings > Manage accounts > the account says which one it used.
- Each account's settings: its name, the name to send with, a new password, "Change mailbox sync settings"
  (download new content every 15 or 30 minutes, hourly, every 2 hours or manually; email from the last 3, 7, 14, 30
  or 90 days or any time; notifications on or off), the servers, and Delete account.

**Syncing.** Mail syncs every account when it opens, when you pull the list down, from the Sync button, and every N
minutes while it is open. It keeps a copy in `~/.local/share/lumia-mail/cache.db` (SQLite): the list shows at once,
and messages you've opened read offline. Each folder keeps its newest 200 messages within the sync window. Messages up to 300 KB come whole with the sync; bigger ones come when you
open them. Changes (read, flag, move, delete) show at once and are then sent to the server; if the server says no,
the folder syncs again. New mail in an inbox while the window isn't in front shows a notification (`notify-send`).

**Pages.**
- **The message list:** the menu button, the folder name in bold with the account's name, and All / Unread /
  Flagged. Messages are grouped by date (Today, Yesterday, the weekday, Last week, ... Older). Each row has the
  sender's picture or initials, the sender, the time, the subject with paperclip and flag marks, and a line of
  preview. Unread messages have an accent bar and their subject in the accent colour; drafts say [Draft] in red.
  - Swipe right to flag and left to delete (Settings > Message list changes both, or turns swiping off).
  - A long press: Mark as read/unread, Set/Clear flag, Archive, Move, Delete.
  - The bar: New mail, Select, Sync, Search. "..." adds Mark all as read and Settings. Select puts check boxes on
    the rows; the bar then has Delete, Archive, Flag and Mark as read, and "..." adds Mark as unread, Clear flag,
    Move, Move to Junk and Select all.
  - Search finds the words in the sender, recipients, subject and preview of the folder, or of all
    folders, among the messages kept on the phone.
- **The menu pane** slides in from the left: the accounts with their unread counts, New mail, the folders (Inbox,
  Drafts, Sent Items, Archive, Junk Email, Deleted Items), More for every other folder, and at the bottom Switch to
  Calendar, People and Settings.
- **A message:** the subject, the sender's picture, name, time, To and Cc, the attachments (a tap opens one, a
  long press offers Open and Save to `~/Downloads`), then the message.
  - The bar: Reply, Reply all, Forward, Delete. "..." adds Archive, Move, Set/Clear flag, Mark as unread, Move to
    Junk (Not junk in Junk) and Download pictures.
  - HTML is shown by Qt WebEngine with JavaScript off, plugins off and a content policy that blocks anything from
    the internet. "Pictures from the internet weren't downloaded" has a Download button; Settings > Reading pane >
    "Automatically download external images" turns that on for every message (off by default, unlike Windows 10
    Mail, so senders can't see when you read). Pictures sent inside the message always show. A tap on a link opens
    the browser; a `mailto:` link opens a new message.
- **New mail, Reply and Forward:** From (a tap picks another account), To with suggestions from your contacts
  (People's vCards, `~/.local/share/kpeoplevcard`), "Cc & Bcc", Subject and the text. Replies quote the message under a line with
  From/Sent/To/Cc/Subject; their subjects start "RE: " or "FW: ". The bar has Attach (a file from Documents,
  Downloads, Pictures and the like), Discard and Send; "..." adds Save draft. Going back with something written saves
  it to Drafts. A tap on a draft in the list opens it for writing. Mail is sent as plain text; the default
  signature is "Sent from my Lumia 950" (Settings > Signature).
- **Settings:** Manage accounts, Message list (swipe actions, preview text, sender pictures), Reading pane
  (auto-open the next message after a delete, don't mark as read, external content), Signature, Notifications and
  About.

Start's Mail tile reads `~/.local/share/lumia-mail/unread.json`:
`{"unread": N, "account": "first account's address", "newest": {"from", "subject", "time"} or null, "updated": T}`.
Mail rewrites it after each sync and each change to read state (a temporary file, then a rename).

**From the package:** Mail and Calendar 16006.10325.20107.0 (ARM). Its compiled XAML pages in `resources.pri`
gave the list header (menu button, bold folder name, account name, the filter), the list rows and date headers
(their margins), the navigation pane (its parts, its 0.37 s slide-in and 0.167 s slide-out), the folder rows (a
48 px icon column, a 4 px selection bar), the reading pane's header and attachments, the compose page's addressing
and Discard/Send, the account pages (the simple and the advanced sign-in, "All done!", account settings, sync
settings) and the settings pages. Its strings came from `hxoutlookintl.dll`; the splash colour (#0078D7) came
from the manifest. Left out: Exchange/ActiveSync and Office 365, OAuth sign-in, POP3, Focused/Other, conversations
(threads), rich-text writing, @mentions, the calendar inside Mail, and the Outlook services.

## Calendar (`apps/calendar/`)

`lumia-calendar` keeps your events, laid out like the Calendar half of Windows 10 Mobile's "Mail and Calendar"
(the Outlook UAP app, 16006.10325.20107.0, from the winapps packages).

**How it works.**
- Each calendar on the phone is one `.ics` file in `~/.local/share/lumia-calendar/calendars/`. `cal_lib.py` reads
  and writes them itself: RFC 5545 events with DTSTART, DTEND or DURATION, all-day dates, time zones (TZID, with
  Windows zone names mapped), RRULE (FREQ DAILY/WEEKLY/MONTHLY/YEARLY with INTERVAL, COUNT, UNTIL, BYDAY with
  "the first Monday", BYMONTHDAY, BYMONTH, BYSETPOS), EXDATE, and RECURRENCE-ID for one changed occurrence. Lines it
  doesn't know are kept as they were.
- Subscribed calendars come from an iCal address (https or webcal), for example Google Calendar's "Secret address
  in iCal format" or an Outlook.com calendar published as ICS. They are read-only copies in `subscriptions/`,
  downloaded when the app opens and every 3 hours while it runs.
- `calendars.json` keeps each calendar's name, colour and check box. `settings.json` keeps the view, the first day
  of the week, week numbers, working hours and the reminder new events get.
- `upcoming.json` holds the next events for Start's Calendar tile:
  `{"updated": <unix seconds>, "events": [{"title", "location", "start", "end", "allDay", "color"}]}`, the
  occurrences that end after now and start within 7 days, from checked calendars, at most 8, sorted by start
  (all-day events start and end at local midnight). It is written (temp file + rename) on every change and at every
  start and refresh.
- **Reminders.** `lumia-calendar --remind` shows them with `notify-send` at the reminder time, also when Calendar is
  closed. It starts at login (`/etc/xdg/autostart/lumia-calendar-remind.desktop`) and from the app when it isn't
  running; only one runs (a lock file). It also keeps `upcoming.json` current and, while the app is closed,
  refreshes subscriptions every 12 hours. Fired reminders are kept in `reminders-fired.json`, so none shows twice.
- Opening an `.ics` file with Calendar shows its events and asks which calendar to add them to.

**Pages.**
- **The header:** the menu, the month (tap: a small month to pick a day from, with a dot under days with events),
  back and forward, and the view button: Agenda, Day, 3 days, Week, Month, Year.
- **Agenda:** each day with events under its name, today always; each event with its time, its length, its
  calendar's colour bar, its title and place.
- **Day and 3 days:** the hours, the all-day row, the events as blocks side by side when they overlap, the hours
  outside working hours shaded, and the time now as a line. A tap on an empty hour starts an event there; a sideways
  swipe goes on.
- **Week:** the seven days in two columns, with a small month in the eighth box. **Month:** six weeks with the first
  events of each day, and the chosen day's list below. **Year:** twelve small months.
- **The menu** (top left): New event, the calendars with check boxes in their colours (hold one for its colour,
  Rename, Refresh and Remove), Add calendars, and Mail, People and Settings.
- **An event:** title, time, how it repeats, place, reminder, calendar and notes; Edit and Delete. A repeating event
  asks "Just this one" or "The whole series".
- **New and edit:** Event name, the calendar, Location, Start, End, All day, Repeat (Daily, Every weekday, Weekly
  on chosen days, Monthly or Yearly on a day or on "the first Monday", until a date or a number of times),
  Reminder and Notes. Back with changes asks "Discard changes?".
- Search, Settings, and the keys from the phone's app: Ctrl+N new event, Ctrl+Alt+1 to 4 Day, 3 days, Week, Month,
  Ctrl+G the small month, Ctrl+E search.

**From the package:** the compiled XAML in its `resources.pri`, read with `tools/pri.py` and `tools/xbf.py`, gave
the header's parts, the small month and its dots, the agenda's day and event rows, the portrait week with its small
month, the month grid with week numbers, the year view, the navigation pane with its colour check boxes and the
calendar menu's colour grid, the event page, the edit page with its repeat section, the settings, the type sizes
(10, 13, 15, 18, 21, 28) and the keys. The splash colour is the manifest's `#0078D7`. Its strings are kept
compressed, so the words are ours. Left out: accounts (Outlook, Exchange, Google sync), meeting invitations and
attendees, the People pivot, sharing, interesting calendars, weather, other calendar systems and printing.

## YouTube (`apps/youtube/`)

`lumia-youtube` shows YouTube laid out like myTube, Ryken Studio's YouTube app for Windows 10 Mobile. The
videos, lists and player are YouTube's own mobile site (m.youtube.com) in Qt WebEngine. On Start and in the menu it
is "YouTube", the name myTube's tile had.

**How it works.**
- One web view with its own profile in `~/.local/share/lumia-youtube/profile` (cache in `~/.cache/lumia-youtube`),
  so the Google sign-in is kept, as in Browser. It says it is an Android phone, so YouTube sends its mobile site.
- Links to other sites open in the browser. YouTube links given to `lumia-youtube` (youtube.com, youtu.be,
  `vnd.youtube:`) open in it; other words are searched. A second start hands them to the running app.
- **Background play** (Settings > Playback > "Continue playing when you leave the app", on by default): a page script
  keeps the Page Visibility API at "visible", so YouTube's site does not pause when the app is minimized or the
  screen goes off.
- No API key, no YouTube data is fetched by the app itself, and nothing is downloaded.

**Pages.**
- **The top bar**, in the colour scheme's top bar colour (the accent colour by default): Back (Linux has no back
  key), Home, the page's title in capitals, Search ("Search away!"), the account picture and "...". On Home the pivot
  sits in the same band: **Watch this** (YouTube's Home), **Subscriptions** and **Account**.
- **Account:** Sign in (Google's sign-in page), or Add account and Sign out; then Favorites, Liked, Watch later,
  Playlists, History and Subscribed to (YouTube's own pages), Settings and About.
- **"...":** Refresh, Copy link, Add to favorites, Open in browser, Favorites, Settings, About.
- **Favorites:** videos kept by the app (`favorites.json`); a hold removes one.
- **Settings:**
  - General: "Show YouTube's own bars" (off: YouTube's top bar and tab bar are hidden under the app's bar),
    "Clear cookies and site data" (at the next start);
  - Theme: Background (System, Light, Dark; YouTube's pages follow from the next start) and myTube's colour schemes
    (Default, Classic 1.0, Classic 2.0, Classic 2.0 (accent), Monotone, True Black/White);
  - Playback: background play.

**From the app:** myTube's compiled XAML (in its `resources.pri`) gave the top bar and its buttons, the 48 px header
row and the 44 px pivot row with their type sizes and opacities, the Account menu's rows, the settings and their
labels, and every colour scheme's colours. Left out: myTube's own player and quality picker, downloads, upload,
Rooms, casting, the categories list, live tiles, TV and Xbox mode, and its donation pages. YouTube removed its
Trending page in 2025, so "Watch this" is YouTube's Home.

**Files and tests (Movies & TV, Mail, Calendar, YouTube).**

| File | Goes to |
|---|---|
| `video/lumia-video`, `video/video_lib.py`, `video/qml/` | `/usr/local/lib/lumia-apps/video/`, with `/usr/local/bin/lumia-video` |
| `mail/lumia-mail`, `mail/mail_lib.py`, `mail/qml/` | `/usr/local/lib/lumia-apps/mail/`, with `/usr/local/bin/lumia-mail` |
| `calendar/lumia-calendar`, `calendar/cal_lib.py`, `calendar/qml/` | `/usr/local/lib/lumia-apps/calendar/`, with `/usr/local/bin/lumia-calendar` |
| `youtube/lumia-youtube`, `youtube/qml/` | `/usr/local/lib/lumia-apps/youtube/`, with `/usr/local/bin/lumia-youtube` |
| `system/lumia-video.desktop`, `lumia-mail.desktop`, `lumia-calendar.desktop`, `lumia-youtube.desktop` | `/usr/local/share/applications/` |
| `system/lumia-calendar-remind.desktop` | `/etc/xdg/autostart/` (Calendar's reminders and Start's Calendar tile while the app is closed) |

- `--selftest` (each program, run by the build) tests the logic without Qt: Movies & TV's library, sorting and
  resume places; Mail's providers, message parsing and building, replies, the cache and a sync against a made-up
  mailbox; Calendar's iCalendar reading and writing, repeats and time zones; YouTube's links, sections and flags.
- `--test-run` goes through every page offline on an `apps.flag` boot: short clips made by ffmpeg for Movies & TV,
  a made-up account and mailbox for Mail (no network), sample events for Calendar, and local stand-in pages for
  YouTube (it loads nothing from YouTube). Nothing is written to the apps' real data in a test run.
- On the phone (test boot facc6753, 2026-12-28) every test run passed with 0 QML warnings, Music's included.
- **Accessibility is on for every Qt app** (the keyboard sets `QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1`), and Qt 5.15
  then crashes when a control (Button, ItemDelegate...) is deleted while it is still inside a parent and its
  visibility changes: the bridge asks the half-destroyed control for its role. Music hit it leaving the Equalizer
  (a ComboBox's delegate model deleting its ItemDelegates in the closed popup; read from the core dump), so the
  Equalizer's presets list draws plain items. Use plain items for ComboBox delegates in new pages too.
