"""The expression package: the primitive vocabulary, rendered on a body's HAL seam.

``dev.md`` section 5 names this a catalog package under ``packages/``
(``platforms: [bot]``, category "Robot body"), consumed by the household
runtime once it exists. No runtime, package host, or engine exists in
this repo yet (``docs/BACKLOG.md``'s RT-00 through RT-06 are unstarted,
gated on hub work this repo waits on), so this package lives in
``body/`` instead: the same reasoning AGENTS.md already gives for
running the household runtime on Bun applies here in reverse, since
this code directly drives the seam's actuator, not household records.
It moves under ``packages/`` the day a runtime can host it; nothing
about its own design changes when it does.

Importing this package registers every body's own renderer
(``renderers.register_renderer``) and its expression hooks
(``seams.set_expression_hooks``), so the shared ``ExpressionEngine``
(``maipai_bot_host.expression.engine``) can look both up by profile id
without hardcoding a single body's module. Import this package before
building an ``ExpressionEngine`` or a ``DashboardServer``.
"""

from maipai_bot_host import seams as _seams
from maipai_bot_host.expression.hooks import ExpressionHooks as _ExpressionHooks

from maipai_body.bodies.stackchan import renderer as _stackchan_renderer  # registers "stackchan"

_seams.set_expression_hooks(
    "stackchan",
    _ExpressionHooks(
        renders_on_device=True,
        expression_device=lambda client: getattr(client, "expression_device", None),
        render_turn_state=_stackchan_renderer.render_cue,
        breathes_asleep=False,
    ),
)
