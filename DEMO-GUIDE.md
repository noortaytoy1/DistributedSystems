# RescueMesh Phase 2 demo: what to press and what to say

Page: http://127.0.0.1:8088 on client PC 1. About 12 minutes. Phase 2 is at the top of the page, A to E in order;
Phase 1 (scenarios 1 to 4) is underneath.

## Before he arrives (5 minutes)

1. Check every PC is on performance mode. On PC 1, for each of the five other PCs:
   `ssh <pc> cat /sys/devices/system/cpu/cpufreq/policy0/energy_performance_preference` prints `performance`.
2. Open the page and press **Start the cloud** (top right). Wait until the three node cards say **Serving**.
3. Press **Start Phase 2 users (100 per client PC)**. Wait one minute: 300 users register, follow their zones,
   find each other and start passing news.

## The one-minute picture (say this first)

- Three cloud nodes, equal peers, no leader. They keep one shared log, so they always agree on the state.
- Phase 2 adds what happens **between the users**: a directory of who is online, users talking directly
  (peer to peer, over UDP), working offline, and claiming resources.
- The rule: anything that must be agreed (who is online, who holds a resource) goes through the shared log;
  everything else (zone news between users) goes user to user and the cloud never carries it.

## A. Register, then discover (scenario 5: peer discovery)

| Press | What appears | Say |
|---|---|---|
| Pick a zone, **1. Register my user here** | "Registered: user 11/1000002 is online in zone 2" | Registering is a write: it goes to all three nodes; one node, picked by hashing the user, puts it in the shared log; every node applies it at the same log position. |
| **2. Ask all three nodes** | Three columns, one per node: the same users, my user starred, each with the log position it read at | A lookup is a read: each node answers from its own copy. Same answer, same log position: the directories are identical. |
| Change "Ask by" to **Medical**, press 2 again | Users with the Medical skill | Look-ups by zone and by skill, as the spec asks. |
| **3. Silence node 2 for 8 s, then ask** | Node 2 red (no answer), "Same answer from 2 nodes"; 10 s later "Node 2 is back, caught up from the log, and agrees again" | A failed node just stops answering; the other two still agree. When it returns it catches up from the log before it answers again. |

If he asks about expiry: a record lives 10 s (the lease), renewed every ~3 s; a late renewal is forgiven for 5 s
(grace); after that the record is removed, at the same log position on every node, because expiry uses the log's
own clock, not each node's clock.

## B. Peer to peer (scenario 6: direct P2P exchange)

| Press | What appears | Say |
|---|---|---|
| **Report an incident in my zone** | "planned by node 3, committed at log position 5541, answered in 126 ms" | The cloud plans the report and commits it once. |
| Watch the list | "50 updates received peer to peer, from client PC 1, 2, 3", each line "from user 20002/5 on client PC 2, 1 hop" | From here the news goes user to user: each program sends it to 3 others in the zone (found through the directory), they pass it on, at most 7 hops, and a copy already seen is dropped. These came from other users' programs, not from a node. The nodes' byte counters show the cloud carries none of this. |

If he asks about local and remote: users of the same program share one process and one endpoint, so news reaches
them by a local call in memory (no message); programs on the same PC send UDP to the PC's own address, delivered
inside the operating system (inter-process, never on the cable); programs on different PCs send the same UDP over
the lab network (remote). Same code for the last two, only the address differs. Calls to the cloud are RPCs to all
three nodes, hidden behind one call by the middleware (report, Table "three ways users meet").

If he asks "is the cloud a relay?": no. In the lab we silenced all three nodes for 20 s with 300 users running:
412 peer updates were still delivered and acknowledged between all three client PCs (report, Table 50).

## C. Offline and back (scenario 7: offline peer)

| Press | What appears | Say |
|---|---|---|
| **1. Go offline** | "OFFLINE. ... peer updates held for it" | A real cut: this program sends and hears nothing. Other users hold the updates meant for us: up to 100 each, 5 minutes, retried every 2 s. |
| **2. Report while offline** | "saved in the outbox under 11-..." | Saved to disk under its own ID. |
| **3. Come back online** | "Back: sent 1, answered 1, expired 0, in 126 ms" and news arrives in B | The outbox is sent; the cloud applies each ID once, so a resend is never planned twice. Offline we may only add things, never change someone else's, so nothing done offline can contradict anyone, except a claim (D). |

## D. Conflicting claim (scenario 8)

| Press | What appears | Say |
|---|---|---|
| **Stage a conflict** | Six steps: offered (log index), claimed online (token), offline, claimed offline (queued), resent as speculative, "reconciliation entry ... open for the owner" | Claims are leases in the shared log: first in log order wins, and the token is the log position, so a stale holder is recognised everywhere. The offline claim no longer fits, so instead of a silent refusal the cloud opens a reconciliation entry. |
| **Late claim wins** or **Keep the first claim** | "resolved, at log index N" | Only the owner of the resource decides. The system settles what it can by itself (a release frees units for waiting entries); only real conflicts go to the owner. |

## E. Optional: the whole cloud for a moment

**Silence all three nodes for 20 s**: reports and look-ups wait and retry, nothing is lost, the nodes come back in step.
Say: users who already know each other keep talking directly; a registration made now waits and is answered when the
cloud is back.

## Phase 1 underneath (scenarios 1 to 4 and 9), 3 minutes

- **1. Normal operation**: the chart (8) shows the three nodes sharing the work. Every report is bid for by all three
  with their expected wait; the lowest wins and plans it.
- **2. Load imbalance**: in the node cards, make one node **5x slower**: its line drops, the others take more. Undo it.
- **3. Server failure**: **Kill** a node under load: its line falls to 0, the others carry on, nobody's report is lost.
- **4. Recovery**: **Start** it again: it replays the log and serves only once it is current, then its line climbs back.
- **9. Scale**: "the report has 337 runs and 98.8 million reports; the cloud held 21,000 operations a second for 5 minutes."

## Questions he may ask, short answers

- **Why P2P at all?** The spec asks for it, and it keeps zone news off the cloud: the cloud stays the place for what
  must be agreed, the users share the rest.
- **Why UDP?** One datagram per update, an acknowledgement and up to 3 tries of 500 ms; no connection per pair of
  the thousands of users.
- **Why not vector clocks for claims?** The shared log already gives one order every node agrees on; a vector clock
  would only say two claims were concurrent, not who wins.
- **What is not agreed?** Zone news and held updates are best effort: a program that dies loses what it held for others.
  Everything in the directory and the claims is agreed.
- **What if a node is down when I register?** The other two take it; with all three down the registration waits and
  is answered when the cloud is back (tested: Table 50).

## After the demo

Press **Stop everything**. If PC 1 was restarted, start the page again:
`cd ~/distributedddd/DIstributedSYstems && HOSTS=experiments/hosts-ph2 python3 ~/rescuemesh-demo/demo_server.py`
