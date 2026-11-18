# What makes a board work

A board is the sketch an engineer who knows the system would draw on a whiteboard in two minutes to explain it to a sharp colleague. The reader looks at it once, often on a phone, and should come away knowing what the system does, the one path that matters, where its state lives, who owns each piece, and what is most likely to go wrong. These rules say how.

## The title is the claim

One sentence of at most 18 words that says how the system works, not what it is called. Name the runtime or language, where working state lives, what the main reply waits for, and where data ends up: "Python API: orders live in Postgres; the shopper's yes waits for the log fsync; a worker emails receipts after." A title a reader could not argue with ("Order service architecture") says nothing.

## One spine, numbered, drawn heavier than everything else

`path` is the one journey the board exists to explain, in 3 to 5 steps, from the person or program that starts it through what the reply waits for and back. Each step's `say` is at most six words in plain verbs: "append and fsync", "tell the shopper yes". Put `waitsFor` on the reply step that waits for an earlier one, and mark `critical` on the store the reply must reach first. Everything else on the board is secondary and is drawn thin and gray; only the spine is blue and numbered.

## Every box says what it does and what it holds

- 4 to 8 blocks: a ninth box means two of them are one thing, or one belongs off the board. A block is a running thing or a place data lives: a person or client (`actor`), a user interface (`app`), a process that answers requests (`service`), background work (`worker`), a store or a log outside the process (`store`, `log`, with its `medium` and a `tag` such as `EBS`, `S3`, `tmpfs` or `Postgres`), someone else's service (`external`), or an SDK or CLI people use (`artifact`).
- `name` is at most three words and carries the technology when that is the point ("Orders in Postgres", "Redis cart cache"). `role` is at most six words on what it does in this design. `about` is two full sentences a reader sees when they open the box: what it does and how, naming its parts in the order a request meets them.
- A store says what it holds in `contents` ("Every order since launch", note "until the nightly export"), and `sealed` says whether the copy is encrypted. State inside a process is not its own box: it is a `store` part with medium `memory` inside the service that holds it.
- `parts` are what a reader sees when they open a box: each with the `shape` of what it does (gate, queue, log, uploader, keys, recovery...) and a role of at most six words. Give parts only to the boxes worth opening, and list a part only when a link or a step starts or ends at it: a part no arrow reaches is refused.
- Several of one thing, such as each team's bucket, are one box. Tests, harnesses, dashboards, docs and code that no longer runs stay off the board.

## Boundaries say who owns what

`groups` are the lines a person would circle: whose machine (`machine`), which operating-system process (`process`, inside its machine), and whose account or organization (`zone`). Label each with the owner in at most five words ("The shop's AWS account", "orders-api process"). Draw only groups that hold a box. A goroutine or thread is part of its process, not a process of its own.

## Edges follow the data, and only the spine is loud

`links` are the arrows a person would draw, 12 at most between boxes and preferably 6 to 8, each from the side that sends the data or the command. `style` is `sync` when the caller waits, `async` for work after the reply, `copy` when data moves to another durable place, `control` for keys, probes, configuration and deploys that carry no user data. A `label` is at most four words a person would write on the arrow. `lanes` names the rows: main path, background and control by default; rename them when the system's own words are better ("Checkout", "After the yes", "Keys").

## The numbers and the catch go on notes where they bite

At most three `notes`, each at most eight words, each anchored `on` the box or `link` it is about. A note carries a number from the code or its docs ("Ids kept 24 h; a later retry is new", "fsync adds 4 ms per order") or the catch a reader would otherwise miss ("The yes waits for the fsync, not the email"). A note without a number or a catch is decoration; leave it out.

## Rank what can go wrong, likeliest real gap first

Read the code for the holes worth asking about: a write acknowledged before it is durable, a crash between two steps, a limit nobody enforces, a recovery path that was never exercised, a key or permission that can disappear. Rank them by how likely each is to be a real gap, not by how dramatic it sounds, and put the likeliest one to three on the board, every time:

- a `badge` on the box or part where the gap bites: its `text` a count and a word of at most eight characters (`1 gap`, `2 asks`), and a tone (`ask` for an open question, `fail` for a traced gap, `warn` for an edge, `ok` for something checked), with `detail` saying the concrete case in one or two sentences;
- a story that walks the likeliest gap, with `mark: "risk"` on the step that goes wrong and `mark: "stop"` where the design refuses on purpose.

Name a gap only when the code shows it. A gap the code's own docs already name is a strength of the design; say so rather than counting it against it.

## Other journeys are stories

`stories` are 2 to 4 other journeys worth walking, in 2 to 6 steps each: a crash and restart, a retry, a delete until the data is gone, a key turned off, a deploy, an outage. `label` is the chip's text in at most two words. A story never retells the spine.

## Plain words

Write for an engineer who has not read this code: the proper term for each thing, no file names unless the file is the point, and no internal ids in prose. Every word on the board is one the reader would use. Never give positions or sizes: the renderer lays the board out from the order you list things in, so list blocks in the order a request meets them. Leave `start` unset, so the board opens on the whole system.
