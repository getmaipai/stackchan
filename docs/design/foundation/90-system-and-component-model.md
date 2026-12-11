# 90 System and component model

Placement: design, all layers (unit firmware, host program, brain adapters). Status: proposal for the owner. Nothing here is built, and [ARCHITECTURE](ARCHITECTURE.md) stays the authority until it is accepted.

Every piece of the robot belongs to one system, and every system is one entry in one manifest file. The docs pages, the test table, the diagram, the build switches and the rule check are all made from that file. The org has good pieces of this already, but no record that ties a system to its components, owner, tests and docs. Worked example: [systems.example.json](systems.example.json).

## What the org already has

| Where | Name | What it models |
|---|---|---|
| Shared spec, vendored at `host/spec-vendor/spec/vocab/robot-api.json` | Robot parts | 25 parts (head, audio, network, system, log, diagnostics and more), each with verbs, state and capability ids, plus 7 whole-robot verbs. This is the outside view: what a brain may call on any body. |
| Shared spec, `vocab/capabilities.json` | Capability vocabulary | 71 flat ids (`mic`, `head_pan_tilt`, `imu`, `network`) that devices, packages and body profiles declare. |
| Shared spec, `schemas/manifest.schema.json` | Package manifest | Installable packages in 12 kinds: needed capabilities, settings keys, permissions, a smoke test, a quality scale. Its `persona` block is the personality of a companion. |
| Shared spec, several files | Character pieces | Personality (`persona`), look (`companion-pack.schema.json`), memory (`memory-record.schema.json`, scopes `companion` and `self`), behavior (`vocab/emotion-map.json`, `presence-states.json`). |
| Bot repo, `body/maipai_body/hal/seam.py` | Body profile | One profile per body (StackChan, Reachy Mini and a fake for tests): capability ids, axes with limits, channels, sensors, physical cuts, speech placement. Docs: `hal-seam.md` and the robot API design of 2026-10-14. |
| This repo, `schema/` | Tables | `tools.json` (201 tools, each with its patch), `memory-budget.json` (59 cost rows), `character.json` (id, name, persona, face, voice, wake phrase). |
| This repo | Switches, keys, ledger | 72 `MAIPAI_` build switches, settings keys in `host/maipai_body/settings_keys.py`, a feature ledger of 1,068 rows, and six proposals in `docs/plan/spec-proposals/` (among them robot description, brain capabilities and memory governor). |

What is missing: a record of the inside. The parts list says a body has a `head`; it does not say which code owns the servos, what layer it sits in, what it may call, how much memory it may take, which tests prove it or where its doc is. Nothing names component types. Nothing records, per body, how far an internal system is built. Character is spread over five shapes and no record names its five facets. Rule 5 of ARCHITECTURE plans a `system.toml` per folder (layer, switch, budget row, tools, events, keys); this note gives that file its full shape. We found no system list in Home's docs.

## What outside practice gives us

We read 13 sources on how teams split a robot or a device (listed at the end). Four ideas fit a small robot with its brain on a host and more than one body:

1. **Zoom levels for architecture docs.** Describe the product, then the places code runs, then the blocks inside each, and show every block first as a black box (what it offers), then as a white box (what is inside). We take the levels and the one page per system.
2. **Components with declared ports**, from car software. A component talks to others only through ports it declares: data it sends (our events) and operations it offers or calls (our calls). Every port belongs to exactly one component, and layers only call down. We take `provides`, `uses`, `events` and `listens`, which makes the layer rule checkable from a file.
3. **Device types built from clusters**, from smart-home standards. A cluster groups state, commands and events; a device type is a required set of clusters; a device lists what it has. Hub integrations add a manifest with a quality scale. We take the status per body and keep our parts and capability ids as the outside vocabulary.
4. **One folder, one build component**, from embedded build systems. Each folder declares what it requires and which config switches it adds; one file maps paths to maintainers; a test file sits beside the code. We take the folder rule, `switch`, `owner` and `tests`.

Two smaller ideas: on-demand systems share one life cycle (off, loaded, running, stopped), which is what `guard::admit` and `stop` already do; and control in three tiers (fast reflex, sequencing, slow planning) matches unit, host and brain. We leave out behavior tree frameworks (our behaviors are a few small state machines), link and joint description formats (the robot description proposal covers physics), and fleet adapters (one robot per home).

## The breakdown

**Four levels.** Robot (one body: `stackchan`, `reachy`, or `none` for a screen or voice-only bot). Place it runs (`unit` firmware, `host` program, `brain`: the own-LLM or Home adapter). System (one owner of some state, in one layer). Component (one piece of a system, of one type).

**Systems.** ARCHITECTURE's 18 become 21: Network, Diagnostics and Character are new, Adoption is renamed, and the travel network becomes a component of Network. The manifest gives each extra and the reserved slot its own entry, 24 in all.

| Layer | Systems (`id`) |
|---|---|
| 1 Foundation | Events and logging (`bus`), Safeguards (`guard`), Storage (`store`), Power (`power`), **Network (`net`)**, Link to the host (`link`), **Identity and pairing (`ident`)**, Updater (`update`), **Diagnostics (`diag`)**, Display and touch (`screen`), Lights (`lights`), Base link (`baselink`, reserved) |
| 2 Voice | Hearing (`hear`), Speech (`speech`), Turn state (`turn`) |
| 3 Body | Motion (`motion`), Body sense (`sense`), Timers (`timers`) |
| 4 Face and character | Animation (`anim`), **Character (`character`)** |
| 5 Extras | Vision (`vision`), Games (`games`), Dance and music (`dance`), Extra faces and overlays (`looks`) |

- **Network** owns the Wi-Fi station, saved networks, the setup hotspot, a Bluetooth setup path (an idea today; layer 0 has Bluetooth off), the travel path and the reconnect policy. Link stops owning anything about the radio.
- **Identity and pairing** owns who the robot is (serial, name, install record) and who it trusts (the pairing record). The heartbeat and the live session stay in Link.
- **Diagnostics** owns the list of self-checks, the health report and the support bundle. Each system registers its own checks, the way it registers tools, so Diagnostics never calls up a layer.
- **Character** owns who the robot is to a person. It sits in layer 4 because it only calls down: it tells Hearing the wake phrase, Speech the voice, Animation the face.

**Component types.** Five, closed:

| Type | What it is | Rule |
|---|---|---|
| `driver` | touches hardware or a stock seam | the only type that may call layer 0 |
| `service` | owns state and offers calls | every call it offers is in `provides` |
| `behavior` | decides when to act | owns no hardware; asks services |
| `asset` | data that is loaded or installed (a model, a face, a character file) | no code; Storage holds the bytes, the reader owns the meaning |
| `adapter` | the host or brain half of a system | reaches the unit only through tools |

Tools, events, settings keys and calls are not components. They are what a component exposes, and each has exactly one owning component. That is why `tool`, `event` and `config` are fields and not types.

**Which system owns a component.** Ask in order; the first yes decides.

1. Does it touch hardware or a shared pool? It belongs to the system that is the one door to that hardware.
2. Does it own a piece of state? It lives with that state. If two systems want the same state, split the state and name both halves (Wi-Fi retry is Network's, session retry is Link's).
3. Is it data? It belongs to the system that reads it.
4. Does it only decide and ask others? It belongs to the highest layer system it calls, or to Character when it is about how the robot acts as itself (idle habits, reactions to touch).
5. Still two candidates? Split it into a driver part and a behavior part. A system is never split by where code runs: the host half keeps the same system id with `runs_on` set to `host` or `brain`.

**Names and ids.**

- System id: one lower-case word, 2 to 12 characters. It is the C++ namespace and the folder name (`motion`, `motion::`, `firmware/src/motion/`). An id never changes; the title may (Adoption to Identity and pairing costs one field).
- Component id: `<system>.<name>`, for example `motion.arbiter`. It is also the row id in `schema/memory-budget.json`.
- Call: `<system>::<name>`. Event: snake case, a fact in the past or a state (`wake_seen`, `net_up`). Switch: `CONFIG_MAIPAI_<NAME>`.
- Tool names on the wire stay as they are (`self.robot.set_head_angles` belongs to `motion.arbiter`). A new tool is `self.<system>.<verb>`.

## The manifest

One schema, `maipai.systems/1`. The source is one `system.toml` in each system folder, so two lanes never edit the same file. `scripts/systems.py` (to write) merges them into `schema/systems.json`, the file every generator reads. No existing org schema fits as a base: the package manifest describes something a person installs, and the parts list describes the outside of a body. The manifest points at both by id (`parts`, `capabilities`, `settings`) and copies neither. It holds names and caps only. Tool arguments stay in `schema/tools.json`, event fields in `events.def`, measured memory in `schema/memory-budget.json`.

| Field | On | Meaning |
|---|---|---|
| `id`, `title`, `purpose` | both | the name rules above |
| `layer` | system | 1 to 5; a component takes its system's layer |
| `owner` | system | the track that answers for it |
| `parts`, `capabilities` | system | ids from the shared robot vocabulary this system serves |
| `type`, `runs_on` | component | one of five types; `unit`, `host` or `brain` |
| `status` | both | per body: `idea`, `designed`, `built`, `proven_virtual`, `proven_unit`, `reserved`, `absent` (the ledger's words) |
| `switch`, `load` | both | the build switch; `always`, `on_demand` or `setup_only` |
| `budget` | both | caps in KB (internal, DMA, PSRAM, flash) and CPU percent, with `basis`: `unset`, `cap`, `estimate`, `measured` |
| `owns` | component | the state only this component may write |
| `provides`, `uses` | component | calls offered; calls made (or tools, for an adapter) |
| `events`, `listens` | component | events it publishes; events it subscribes to |
| `tools`, `settings` | component | tool names and settings keys it owns |
| `tests`, `docs` | both | paths that exist in the repo |
| `safety` | component | `none`, `privacy` (mics, camera, memory, anything that leaves the robot), `physical` (moves, heat, battery), `trust` (keys, passwords, pairing, updates) |
| `never` | system | the rules of ARCHITECTURE, one line each; each needs a named test |

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema", "$id": "https://example.com/maipai/system-manifest.json", "title": "SystemManifest",
  "type": "object", "additionalProperties": false, "required": ["schema", "bodies", "layers", "systems"],
  "$defs": {
    "names": {"type": "array", "items": {"type": "string"}},
    "state": {"enum": ["idea", "designed", "built", "proven_virtual", "proven_unit", "reserved", "absent"]},
    "kb": {"type": ["number", "null"], "minimum": 0}, "switch": {"type": "string", "pattern": "^CONFIG_MAIPAI_[A-Z0-9_]+$"},
    "load": {"enum": ["always", "on_demand", "setup_only"]},
    "budget": {"type": "object", "additionalProperties": false, "required": ["internal_kb", "dma_kb", "psram_kb", "flash_kb", "cpu_pct", "basis"], "properties": {
      "internal_kb": {"$ref": "#/$defs/kb"}, "dma_kb": {"$ref": "#/$defs/kb"}, "psram_kb": {"$ref": "#/$defs/kb"}, "flash_kb": {"$ref": "#/$defs/kb"},
      "cpu_pct": {"type": ["number", "null"], "minimum": 0, "maximum": 100}, "basis": {"enum": ["unset", "cap", "estimate", "measured"]}}},
    "component": {"type": "object", "additionalProperties": false, "required": ["id", "type", "title", "runs_on", "status", "tests", "safety"], "properties": {
      "id": {"type": "string", "pattern": "^[a-z][a-z0-9]{1,11}\\.[a-z][a-z0-9_]{1,23}$"}, "type": {"enum": ["driver", "service", "behavior", "asset", "adapter"]},
      "title": {"type": "string", "maxLength": 60}, "runs_on": {"enum": ["unit", "host", "brain"]},
      "status": {"type": "object", "required": ["stackchan", "reachy", "none"], "properties": {
        "stackchan": {"$ref": "#/$defs/state"}, "reachy": {"$ref": "#/$defs/state"}, "none": {"$ref": "#/$defs/state"}}},
      "switch": {"$ref": "#/$defs/switch"}, "load": {"$ref": "#/$defs/load"}, "budget": {"$ref": "#/$defs/budget"},
      "owns": {"$ref": "#/$defs/names"}, "provides": {"$ref": "#/$defs/names"}, "uses": {"$ref": "#/$defs/names"},
      "events": {"$ref": "#/$defs/names"}, "listens": {"$ref": "#/$defs/names"}, "tools": {"$ref": "#/$defs/names"},
      "settings": {"$ref": "#/$defs/names"}, "tests": {"$ref": "#/$defs/names"}, "docs": {"$ref": "#/$defs/names"},
      "safety": {"enum": ["none", "privacy", "physical", "trust"]}}},
    "system": {"type": "object", "additionalProperties": false, "required": ["id", "title", "layer", "owner", "parts"], "properties": {
      "id": {"type": "string", "pattern": "^[a-z][a-z0-9]{1,11}$"},
      "title": {"type": "string", "maxLength": 40}, "purpose": {"type": "string", "maxLength": 200},
      "layer": {"type": "integer", "minimum": 1, "maximum": 5}, "owner": {"type": "string"},
      "parts": {"$ref": "#/$defs/names"}, "capabilities": {"$ref": "#/$defs/names"},
      "status": {"type": "object", "properties": { "stackchan": {"$ref": "#/$defs/state"}, "reachy": {"$ref": "#/$defs/state"}, "none": {"$ref": "#/$defs/state"}}},
      "switch": {"$ref": "#/$defs/switch"}, "load": {"$ref": "#/$defs/load"}, "budget": {"$ref": "#/$defs/budget"},
      "never": {"$ref": "#/$defs/names"}, "docs": {"$ref": "#/$defs/names"},
      "components": {"type": "array", "items": {"$ref": "#/$defs/component"}}}}
  },
  "properties": {
    "schema": {"enum": ["maipai.systems/1"]}, "note": {"type": "string"},
    "bodies": {"type": "array", "items": {"type": "object", "additionalProperties": false, "required": ["id", "title"], "properties": { "id": {"type": "string", "pattern": "^[a-z][a-z0-9_]{1,11}$"}, "title": {"type": "string"}}}},
    "layers": {"type": "array", "items": {"type": "object", "additionalProperties": false, "required": ["n", "id", "title"], "properties": { "n": {"type": "integer", "minimum": 0, "maximum": 5}, "id": {"type": "string"}, "title": {"type": "string"}}}},
    "systems": {"type": "array", "items": {"$ref": "#/$defs/system"}}
  }
}
```

A new body adds its id to `bodies` and to the two `status` shapes. The test checker in `host/tests/schema_mini.py` does not follow `$ref` or `pattern` yet, so the adoption step either teaches it both or inlines the shared shapes. We checked the example against the inlined form.

## What the one file generates

| Output | Made from | Replaces |
|---|---|---|
| A page per system in `docs/systems/<id>.md`, plus an index | `title`, `purpose`, `owns`, the component table, calls, events, tools, settings, `never`, `tests` | the hand-written system lines in ARCHITECTURE |
| Test coverage table | one row per component, one column per body, the cell is the status and the count of `tests` | nothing today; it is new |
| Architecture diagram | a box per layer, a node per system, an arrow per distinct `uses` pair | hand edits to `architecture.mmd` |
| Build switches | a Kconfig entry per `switch` that depends on its system's switch and layer; the start table in layer order; tool registration; the budget table | stacking on the switch and tool files (rule 5) |
| Rule check in `scripts/check.sh` | the six rules below | the include-direction and budget-row checks, which it feeds |

The rule check fails when:

1. A `uses` entry of a unit component names a system in a higher layer. The same pairs are then checked against the real `#include` lines, so the file and the code cannot disagree.
2. A state name, tool, event, settings key, call or component switch has two owners, or a component id does not start with its system id.
3. A `uses` or `listens` entry names a call or event that no component declares. Until every system is filled in, an open event name is a warning.
4. A component with a switch has no budget, or the budgets of a layer add up past the caps of ARCHITECTURE.
5. A system with a `built` component has no doc, or a `built` component with a safety class other than `none` has no test.
6. A tool is missing from `schema/tools.json`, a part or capability id is missing from the vendored vocabulary, or a `tests` or `docs` path does not exist.

A draft of the check (rules 1 to 3, 5 and 6, and the switch half of rule 4) ran on the example: 0 errors, 9 warnings. Six are events whose owners are still index rows. Three are built components with a safety class and no test named yet; rule 5 will fail those once the stand-in statuses are real. With a call from Hearing up to `motion::request`, a second owner for `mute` and an unknown type added, it reported exactly those 3 errors.

## Worked example

[systems.example.json](systems.example.json) fills in four systems with 19 components. The status and budget values there show the shape; they are stand-ins until the ledger and the bench fill them.

- **Network** (5): Wi-Fi station, saved networks, reconnect policy, setup hotspot (`setup_only`, today's Adoption budget row until it is split), travel path (`on_demand`, today's travel row).
- **Motion** (4): gates and arbiter, limiter, servo driver, the reserved second actuator. All `physical`.
- **Hearing** (5): mic capture, wake engine, wake model (an asset), listening window, mute. Character sets the wake phrase through `hear::wake_config`, which is allowed because layer 2 is below layer 4.
- **Character** (5): one component per facet. Other bots reuse the model and mark what they lack as `absent`.

| Facet | Component | Existing shape it uses | Runs on |
|---|---|---|---|
| Identity | `character.identity` | `schema/character.json` (id, name, language, wake phrase) | unit |
| Personality | `character.personality` | the `persona` block of the package manifest | brain |
| Look | `character.look` | the companion pack; here a face recipe | unit |
| Behavior | `character.behavior` | the emotion map and presence states | unit |
| Memory | `character.memory` | memory records with scope `companion` | brain |

## Worked case: what draws the face

The question "what draws the sleepy face" had three different answers in one day, none proven. The manifest now holds the answer. A component that puts something on the screen carries a `draws` list, and `scripts/gen-systems.py` prints it as the "What draws what" table of the system page (`docs/dev/systems/anim.md`). The `draws` field is local to this repo until the shared schema takes it.

| Face state | Component that draws it | Status on StackChan |
|---|---|---|
| Every state of the default Big eyes face: idle, sleepy, sleeping, each emotion, thinking, speaking, listening, privacy looks, dance and reaction faces | `anim.bigeye` (live shapes) | built, measured on the bench robot (`layers_live` true) |
| Every state of any other recipe, when its part pictures are ready | `anim.kit_sprites` | built, proven on the host only |
| A state of any other recipe that the sprites cannot show | `anim.kit_frames` (whole-frame picture) | built |
| Which of the three runs | `anim.kit_face` picks on each tick, by the recipe | built |
| The word of a dance or reaction face | `anim.named_faces` turns it into flags or a frame number | built |
| Eyes and mouth of the stock avatar | nothing: `anim.avatar_shell` holds state only (patch SF239 deleted the drawing) | built |
| Overlays above the face | `looks.overlay` | built |

The measured read, the file and line for each state and the gaps are in [how-it-works/face-and-animation.md](how-it-works/face-and-animation.md). The same pattern covers every area. The manifest has an `areas` list: each area names its systems, its pieces (owner, files, status, the read-only proof), its gaps, what is unproven, its patches and the fields `stackchan map` reads from the robot. `scripts/gen-how-it-works.py` builds [00-how-it-works.md](00-how-it-works.md) and one page per area from that list and from the code (patch files, unit tools, build switches, self-checks, settings keys, face recipes, build kinds). `bash scripts/check.sh` fails when a page differs from a fresh run, when a patch, tool or settings key has no owning area, or when an area names a file that is gone.

## What changes if this is accepted

1. ARCHITECTURE gets the three new systems, the rename and budget rows for them. The Adoption row is split between Network and Identity and pairing. The travel row moves under Network and keeps its switch and its 18 KB.
2. The pairing record moves from Link to Identity and pairing. Link reads the key and keeps the session. This needed the owner's yes, because it changes a state owner; the owner gave it on 2026-11-23 and the manifest (`docs/design/foundation/systems.json`) already has it: `ident.pairing` owns `pairing_record` and provides `ident::trusted_host`, and `link.session` and `link.psk` only use it.
3. The schema joins `docs/plan/spec-proposals/` with valid and invalid fixtures, and is offered to the shared spec so the bot repo's body profiles can fill in `status` for their bodies.
4. Phase 1 writes a `system.toml` for each system as its folder is made. Until then `schema/systems.json` can be kept by hand.

Open points: whether `none` means a bot with no body (our reading), and whether the Bluetooth setup path is wanted, since it turns a layer 0 switch back on.

## Sources

Checked 2026-11-23.

- Architecture documentation levels: [C4 model](https://c4model.com/), [arc42 building block view](https://docs.arc42.org/section-5/)
- Components and ports: [AUTOSAR virtual functional bus](https://www.autosar.org/fileadmin/standards/R25-11/CP/AUTOSAR_CP_TR_VFB.pdf)
- Device types and clusters: [Matter data model](https://handbook.buildwithmatter.com/how-it-works/data-model/), [Home Assistant integration manifest](https://developers.home-assistant.io/docs/creating_integration_manifest)
- Build components and switches: [ESP-IDF component dependencies](https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-guides/build-system-v2/component-dependencies.html), [ESP-IDF Kconfig reference](https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-reference/kconfig-reference.html), [Zephyr devicetree bindings](https://docs.zephyrproject.org/latest/build/dts/bindings.html), [Zephyr maintainers file](https://github.com/zephyrproject-rtos/zephyr/blob/main/MAINTAINERS.yml), [Zephyr test runner](https://docs.zephyrproject.org/latest/develop/test/twister.html)
- Life cycle and hardware claims: [ROS 2 managed nodes](https://design.ros2.org/articles/node_lifecycle.html), [ros2_control hardware components](https://docs.ros.org/en/jazzy/p/hardware_interface/doc/hardware_components_userdoc.html)
- Three control tiers: [Three-layer architecture](https://en.wikipedia.org/wiki/Three-layer_architecture)
- Read and left out: [BehaviorTree.CPP](https://www.behaviortree.dev/), [SDFormat](http://sdformat.org/spec), [Open-RMF fleet adapters](https://osrf.github.io/ros2multirobotbook/integration_fleets_adapter_tutorial.html)
