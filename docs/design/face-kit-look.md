# One active robot look

Each unit has one active look: a style or a character kit.
The face config remains the only saved copy of the style name.
A small adjacent JSON record stores mode and its display label.
Changing style clears a kit before pushing the face config.
A refusal or lost connection during clear does not block a style change.
A kit becomes active only after the robot accepts its recipe.
Character use and face reset return the active mode to style.
The face config endpoint returns the active look for the dashboard.
The dashboard and Personalize page show the same plain Look line.
