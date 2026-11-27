# The event: 12th CASSINI Hackathon, Prague

Researched 2026-11-27 from cassini.eu, the Prague location page and the official
Application Guide (April and November 2026, update 2025-12-02). Anything marked
**unconfirmed** must be checked with the organisers (Discord or at the venue).

## Hard facts

| | |
|---|---|
| Theme | **Defence & Security: EU Space for Peace and Resilience** |
| Weekend | Fri 27 Nov 2026, 19:00 – Sun 29 Nov 2026 |
| **Submission deadline** | **Sun 29 Nov, 15:00** (local pitches start 15:15) |
| Winners (local + central) | Sun 29 Nov, 18:00 |
| European Demo Day | Wed 2 Dec 2026 (online; only the 10 local winners pitch) |
| Venue | Impact Hub Prague, open 24/7 during the event, shower available, bring a mat and sleeping bag |
| Organiser | Prague Innovation Institute (PII), an agency of the City of Prague |
| Space data in scope | Copernicus (Earth observation), Galileo + EGNOS (GNSS), IRIS², GOVSATCOM, EU SST |

### Prague schedule

| When | What |
|---|---|
| Fri 16:00 / 17:00 / 18:00 / 19:00 | Doors open / Czech opening / central hub welcome / **hacking starts** |
| Fri 18:30, 20:00 | International sharing session; workshop: Business Modelling |
| Sat 09:00 | Yoga (bring a mat) |
| Sat 10:00 / 14:00 / 16:00 / 17:30 | Central sessions: Needs Analysis / Product-Service / Pitching / Roadmap Building |
| Sat 11:00 | Workshop "ČSOB StartIt: Validation Mistakes" |
| Sat 18:00 | Round-up |
| Sun 13:30 | Deadline reminder |
| **Sun 15:00** | **Submission deadline**, 15:15 local pitching |
| Sun 18:00 / 19:00 | Winners / venue closes |

## Rules that can disqualify us

1. **Team:** at least **3 people**, with at least **one business and one technical
   profile**, solving a problem inside **one** of the three challenges.
2. **Fresh code rule:** "all code must be written at the hackathon or publicly
   available". No private code from before Friday 19:00. Public libraries, public repos
   and public notebooks are fine; say which ones you used.
3. **Not for existing start-ups** to pitch an existing product.
4. Participants are adults resident in the EU (or a Horizon Europe associated country).

## How we are scored (Rules of Contest, section 4.5)

| Criterion | Points |
|---|---|
| **Relevance** of the prototype **and business idea** to the theme/challenge | 0–5 |
| **Innovativeness** of the prototype and **value created for future users and customers** | 0–5 |
| **Quality of the team** | 0–5 |

Max 15. Ties go to the higher Relevance score, then Innovativeness. The same criteria
apply locally and at Demo Day.

What this means for us:
- **A third of the score is the team.** Show who does what and why we are credible
  (roles, skills, a mentor we validated with). Do not leave this to the last slide.
- **"Business idea"** is in criterion 1: name a paying customer and a user, not only a
  technical demo.
- Innovation is judged as **value for users**, not technical novelty alone.

Source: Rules of Contest PDF linked from the Prague page (the file is the 2024
version, `.../2024-09/Rules of Contest - Cassini Hackathons Prize after Corrigendum
1.pdf`; ask the organisers if a newer version applies).

## What we must submit (Sun 15:00, on TAIKAI)

The project page on **TAIKAI** (https://taikai.network/cassinihackathons) is the only
valid submission. It is in English and must be **marked as completed** by **15:00**.
Submit early: the rules say "in case any IT issues arise".

Required on the project page (Rules 3.2.2):
1. **Short summary of the project, max 2 pages**
2. **Team coordinator**: the contact person for EUSPA
3. **All team members**, with short bios and **roles**
4. If available, a **link to a video or screen capture** of the prototype
5. The **link to the theme and to (at least) one challenge**
6. **How we use space data, information, services and signals**
7. **All APIs, SDKs, frameworks and libraries** used (FlyPix, CDSE, ...)
8. Any **unique hardware** used
9. Optional: **GitHub link** to open-source code (this repo is private; make it public
   or mirror it before submitting, if we want this)

TAIKAI setup (Participant Playbook): every member registered on TAIKAI for the
**same location (Prague)**; one member creates the project (title + short description),
adds the members, sets the **location tag** and the **country**, picks the
**challenge category**, then **publishes**. Do this on Friday or Saturday morning,
not on Sunday.

Each person can be in only one team, and each team submits one solution.
Winners must later add Galileo/Copernicus/EUSPA branding to their marketing, and the
top 5 at Demo Day send ID and declaration forms. The team keeps full IP.

## Prizes

- Prague: 1st **€2,000**, 2nd €1,500, 3rd €500. The local winner goes to Demo Day.
- Europe (Demo Day): 1st €5,000, 2nd €3,000, 3rd €1,000, plus 100 hours of mentoring over 6 months.
- Sponsors in kind: MANA, RPishop.cz (Raspberry Pi), foodora.

## The three challenges (official wording, condensed)

### 1. Cybersecurity for space-based strategic enablers
Galileo and Copernicus underpin positioning, navigation, surveillance and monitoring,
and are vulnerable to cyberattacks, especially in conflict zones. Build products,
devices or services that use Copernicus and Galileo data and signals to **validate
signals**, **identify anomalies using Earth observation data**, and **improve
cybersecurity across Europe**. Summary: "Leverage GNSS and Earth observation data to
strengthen the cyber-resilience of critical services and infrastructures."

### 2. Space-enabled crisis response and civil resilience
"Real-time, trusted information" for humanitarian actors and first responders:
- **map conflict damage** using Earth observation data
- **support the creation of routes for goods and people** using Galileo
- **enhance the safety and resilience of civilian infrastructure**

Prague challenge-2 partner: **VFN Praha** (General University Hospital), mentor
Petr Kostelka.

### 3. Countering transnational crime and terrorism with space data
Arms trafficking, smuggling, extremist networks:
- **monitor borders and critical infrastructure**
- **detect smuggling routes and patterns**
- **strengthen the safety and resilience of European nations**

Prague framing: "As an important hub for EU and NATO operations, Prague has an
increasing need for space-enabled conflict monitoring, aid coordination, and regional
stability."

Idea shortlist and how well each fits our tools: `docs/challenges.md`.

## People on site worth talking to

| Mentor | Organisation | Ask them about |
|---|---|---|
| Petr Kostelka | VFN Praha | hospital crisis logistics, the real problem behind challenge 2 |
| Tomáš Duša | GNSS Centre of Excellence | Galileo, OSNMA, jamming/spoofing (challenge 1) |
| Jakub Karas | UAV Alliance | drones, border and infrastructure monitoring |
| Naďa Sokolová | DefenceHub CzechInvest | who buys this in defence; business model |
| Adéla Boráňová | ESA BIC | incubation after the hackathon; pitch |
| Pavel Novák | Stellar Exploration | space hardware |
| Adam Dvořák | Tech Horizons | tech / product |
| Nick Hermansky | Interlink CS | security / IT |

Talking to a mentor early (Friday or Saturday morning) and quoting them in the pitch
("VFN told us that...") is the cheapest way to show problem validation.

## Pre-event training (recordings, worth 10 min each)
Intro to Copernicus Data Space Ecosystem, Copernicus Browser, openEO, Jupyter
Notebooks, Galileo & EGNOS. Links are on the CASSINI Tools page:
https://www.cassini.eu/hackathons/node/104

## Sources
- https://www.cassini.eu/hackathons/ (challenges, central agenda)
- https://www.cassini.eu/hackathons/czechrepublic (Prague page)
- https://www.cassini.eu/hackathons/node/106 (dates, organisers)
- https://www.cassini.eu/hackathons/node/104 (tools)
- Application Guide PDF: https://www.cassini.eu/hackathons/sites/default/files/2025-12/Application%20Guide%20April%20and%20November%202026_update%202025-12-02.pdf
- Rules of Contest PDF: https://www.cassini.eu/hackathons/sites/default/files/2024-09/Rules%20of%20Contest%20-%20Cassini%20Hackathons%20Prize%20after%20Corrigendum%201.pdf
- Participant Playbook, 12th edition: https://www.cassini.eu/hackathons/sites/default/files/2026-10/Participant%20Playbook_12th%20CASSINI%20Hackathon.pdf
