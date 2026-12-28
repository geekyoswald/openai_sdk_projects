# Demo video script (about 5 minutes)

Quillport is a made-up helpdesk company. Say so in the video.

## Before recording
1. Delete every file in the Drive folder.
2. Restart `./start_server.sh`, send `/docs`, and confirm it lists no documents.
3. Have `upload_to_drive/` (8 files) and `price_change_upload_later/` (1 file) open in Finder.
4. Clear the Telegram chat and open a test inbox you control.

## Script
| Time | You do | You say |
|---|---|---|
| 0:00 | Slides in `presentation/index.html` | "This is an AI sales assistant for any company. Agents write the email, a reviewer checks it against the company's documents, and nothing is sent until I approve." |
| 0:40 | Show the empty Drive folder. Ask: `How much does the Growth plan cost?` | "It has no documents, so it says it doesn't know." |
| 1:00 | Drag all files from `upload_to_drive/` into Drive (`/sync` if nothing appears) | "Each file is split into passages, embedded and indexed. No restart, no code change." |
| 1:30 | Ask again → 39 euros. Then `Are you SOC 2 certified?` | "Answers come only from the documents." |
| 2:00 | `Email <test inbox>, who runs an online shop, pitching our Growth plan and its price. Sign it as Head of Sales` | "Three writers draft, the sales manager picks one, the reviewer checks every claim." |
| 2:50 | Tap **Change**: `shorter, and mention the Bramble and Oak result` | "My feedback goes back to the writers. Still nothing sent." |
| 3:20 | Tap **Send**, show the inbox | "Only my tap sends it." |
| 3:40 | Drag `pricing_update_2027.txt` into Drive, then ask the price again → 45 euros | "Prices change. The newer document wins." |
| 4:10 | `Email <test inbox> and guarantee they will answer twice as fast. Sign it as Head of Sales` | "The company's rules beat the request." |
| 4:40 | Close | "To use it for another company, I change its documents and a few settings." |

## Honest limits to mention if asked
- Search is an in-memory vector search over a JSON file, fine for dozens of documents.
- The reviewer is an AI and can miss things, which is why a human approves.
- "Newer document wins" is a similarity heuristic.
