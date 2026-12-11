# Owner test plan: try the robot yourself before any release

Do these in order, on the robot, with the host on your Mac. Each step says what you should see and what to tell us if you do not. Write one line per step: the step number, "ok" or what went wrong. A photo of the screen helps. About 60 minutes in one sitting.

Before you start: the host is running (`stackchan check` says ok), the robot is charged, and you have the build you are testing (a signed test release or the latest image from the release folder).

## 1. Flash
Open the web flasher page, plug the robot into the Mac, press Install.
- You should see: the list of releases, the test box unticked, a progress bar, then the robot restarting by itself. The image is the "nofont" kind (decision 37): after the first run, open Robot, More settings and check that the image kind says nofont and the firmware line does not say "older than this host expects".
- Report: any error text word for word, and how far the bar got.

## 2. First run
The robot starts its first-run screens.
- You should see: language, then a name to pick, then how it should think (Home or your own model). Skip and Back work on every step.
- Report: a step where a button did not react to your finger, or text that is cut off or wrong.

## 3. Wi-Fi
Connect it to your home Wi-Fi from the setup page (join the `stackchan-` network on your phone, enter the six-digit code from the robot screen).
- You should see: the robot joins and shows the host address it will use.
- Report: if the page did not open, if the code was refused, or how long joining took.

## 4. Pair
Open the settings page (Home), press Pair your robot, enter the six-digit code.
- You should see: the robot appears on Home as online with a battery bar, and "Pair your robot" gets a tick.
- Report: wrong code messages that did not tell you what to do.

## 5. A voice turn
Say the wake word, then ask "what time is it?" and "tell me a joke".
- You should see: the face perks up and a tone plays, a spoken answer with captions, then it listens a few seconds for a follow-up.
- Report: the delay in seconds from the end of your sentence to the first word, and any time it answered itself or ignored you.

## 6. Games, including tilt
Open Games on the robot. Play one touch game (Memory Match), then Do It, then Balance and Maze if they are in the list.
- You should see: big buttons that react at once, sounds with the lights, a best score kept after you leave. Balance and Maze follow how you tilt it, smoothly. Then press Quiet now to full quiet (tap above the eyes) and try Mole Pop and Four in a Row: they play silently, with no light ring. Do It and the question games do not start in full quiet and show a readable panel saying why.
- Report: any game that froze, any button too small for your finger, tilt that jumps or lags.

## 7. Faces and styles
On the dashboard open Robot, Look and feel. Change the face color, then the style. Try a Character on the Look page.
- You should see: the face change on the robot within a second or two. Each style tile says In use, Installed, Not installed or Not on this unit yet. Pick Cat: the page says "Installing Cat...", then the face changes and the tile says In use. Pick a Character (Clover or Bruno) and check face, color and the way it talks. If the page says the firmware is older than the host expects, update the firmware first (step 11).
- Report: a style that stayed "Not installed" after the install line, a tile state that does not match the face, or a message that did not make sense.

## 8. Captions
Ask a long question so the answer runs long. Then switch on Interpreter (More, Interpreter), pick a language, and say a short sentence.
- You should see: the answer as short caption rows of at most 36 characters, each on screen long enough to read. With "Speak it" off, the translation shows as captions only.
- Report: rows cut mid-word, captions that vanish too fast, captions that stay after the robot stops.

## 9. Offline lines
Turn the host off (`stackchan service stop`), wait a minute, then touch the robot and talk to it.
- You should see: a short wordless mumble and captions, no error screen. Turn the host back on; the robot reconnects by itself.
- Report: silence, a frozen face, or a reconnect that took more than two minutes.

## 10. Quiet hours
In the dashboard open Safety or More, Quiet hours, set the start to two minutes from now, and press Quiet now once.
- You should see: Quiet now dims the screen and lights at once. At the start time the robot goes quiet by itself and stops speaking up; at the end it wakes again.
- Report: a time that did not switch, or sounds that played during quiet time.

## 11. Update
With a second signed build ready (a higher build number), run the update from the host or the robot's update screen.
- You should see: the robot downloads, shows an update screen, restarts and reports the new version on its About screen. A build with a wrong signature is refused with a message.
- Report: the version before and after, and any refusal text word for word.

## Not in this list
Away from home (Tailscale) is optional and not part of this test. The language coach phrases are not yet reviewed by a native speaker.
