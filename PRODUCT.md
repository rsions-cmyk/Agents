# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

One person: a lecturer and researcher at BUas (Breda University of Applied Sciences) who is also on the ISTTE board. They handle email for three projects (teaching, research, ISTTE board work) plus an "other" tray, across Outlook (BUas) and Apple Mail.

They use attaché on a MacBook at a desk, with a trackpad or mouse, in focused sessions a few times a day, mostly after one of the three mail rounds. They do not use keyboard shortcuts, in attaché or in other apps. Nothing may depend on shortcuts; they can stay as a hidden extra.

## Product Purpose

attaché prepares email, tasks and calendar so the user can deal with them safely and quickly, and the user does the sending. It started as a way to make automation easier, safe and fast. It has grown into something the user has lost track of. The user names three causes:

- too much on each screen;
- too many places to look;
- not being able to see what attaché has already done (filed, marked read, decided).

A session succeeds when two things happen, in this order:

1. The user sees what matters today: events, deadlines and what is waiting. Nothing slips.
2. The user clears the mail that needs them quickly. Each mail is answered, decided or turned into a task.

## Positioning

attaché is a personal chief of staff for one person's mailbox, not a mail client. Claude sorts every mail by what it asks of the user (reply, decide, do, check yourself) and writes a draft in the user's own style. It marks what it doesn't know as `[FILL IN: …]` gaps and won't send until they are filled. It checks Sent to see what is already answered. Sensitive data never leaves the Mac unprotected, and the user stays the one who decides and sends.

## Operating Context

- **Runtime.** It runs locally on the user's MacBook at `http://127.0.0.1:8765`, served by `mailagent/web.py` from the single file `mailagent/static/app.html`. The Python package is still called `mailagent`.
- **Mail rounds.** There are three mail rounds each working day (07:45, 12:45 and 16:15 by default). Each round fetches mail, applies local rules, and has Claude sort it and draft replies.
- **Sources.** It reads from Outlook/Exchange and Apple Mail. It writes drafts to Drafts or opens reply windows in Mail, files mail into folders, flags mail that has a task, and adds events to the Calendar app.
- **Views in use.** The user uses all four main areas: clearing To do, Planning (tasks next to the calendar), Tidy up (bulk filing and binning) and the chat under a mail ("Ask Claude").

## Capabilities and Constraints

- **Autonomy stays as it is.** attaché suggests and the user confirms every action. Nothing moves without a click. Learned suggestions such as "usually binned" or a suggested folder only highlight a choice.
- **Send stays.** Sending straight from attaché is wanted, but it must become safer: show To and Cc, and allow a short undo window. Reply in Mail remains the other route.
- **Effects on the real mailbox must be visible.** Today some happen without notice: opening a mail marks it read in Mail, and handled mail is filed. The user must be able to see what attaché did and undo it.
- **Privacy.**
  - Student numbers and IBANs are replaced with codes before anything goes to Claude.
  - Senders on `nooit_naar_claude` never go to Claude and are handled with the local model only.
  - The Cc line is not stored.
  - Appointment titles stay on the Mac.
- **Language.**
  - The UI and all text Claude writes for the user are in British English.
  - Reply drafts follow the language of the mail, often Dutch.
- **Terminology in use:**
  - groups: To do, Reply, Decide, Do, Check yourself, Awaiting reply;
  - views: Planning, Tidy up, Handled, Older email, Today, Next up;
  - actions and states: Reply in Mail, Send, Done, Wrong suggestion, Looks answered, open points, `[FILL IN: …]`.
- **Open:** the current number of places is too many, and which views should merge or disappear is undecided. Shape and new-work will decide it.

## Brand Commitments

- **Name:** attaché. A diplomat's assistant, an attaché case, attachments.
- **Tagline:** *Minding the details.*
- **Logo:** the é from Young Serif (SIL OFL). Its eye is a tilted briefcase with a small handle, and the accent is brass. The vector files are in `ontwerp/` (`attache-merk.svg`, `attache-vierkant.svg`, `attache-dock.svg`, `attache-klein.svg`). The app icons are in `mailagent/static/`.
- **Look and feel (chosen 2026-12-08):** the category standard played straight: a calm, Mac-native mail and task app, with Things 3 as the craft bar. Two additions are taken from the "red box" direction:
  - Each mail is labelled with what it asks of you, each label in its own colour, in the list and on the open mail: For signature (reply ready), For decision, For action, For information.
  - Direct insights: a one-line summary of what the sender wants at the top of the open mail, and a Today line with counts and what attaché already did.
- **Voice:** a calm, competent assistant. It states plainly what it prepared and what it did not do ("Claude sends nothing; you still reply yourself").

## Evidence on Hand

- The live app with real mail data, which must never be quoted outside the user's machine.
- A three-minute in-app introduction with example mail.
- Design notes in `ontwerp/` (`chat-over-concept.md`, `veilige-basis.md`, `leren-van-wijzigingen.md`, `checklist-zondag.md`).
- A first critique on 2026-12-08: 27/40, saved in `.impeccable/critique/`. Its two main problems were a crowded open-mail panel and the draft buried under "Looks answered".
- There are no users other than the owner. Do not invent testimonials, metrics or other users.

## Product Principles

1. **Today first, then clear.** Every session opens on what matters today, and then gets out of the way so mail can be cleared quickly.
2. **One thing at a time.** Each screen asks one clear question or offers one clear next step. Everything else waits until it is asked for.
3. **Show what attaché did.** Anything that changed the real mailbox or calendar can be seen and undone. Make these effects visible, never hidden.
4. **The user decides and sends.** attaché prepares, suggests and highlights, and never acts without a click.
5. **Fewer places.** A feature earns its own place only if it is used every day. The rest folds into the places that are.
