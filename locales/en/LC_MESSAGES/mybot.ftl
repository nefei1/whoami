start = 👋 <b>Greetings!</b> With this bot, you can play the game <b>"Who am I?"</b> — guess the role that other players have chosen for you!

    <b>👑 Commands for administrators:</b>

    /game — 📝 Start registration for the game  
    /start_game — 🚀 Force start the game  
    /stop — 🛑 Stop the game/registration
    /settings — ⚙️ Chat settings 

    <b>🙋‍♂️ Commands for players:</b>

    /start — Show this message  
    /top — 📊 Chat statistics  
    /statistic — 🧾 Your personal statistics  
    /leave — 🚪 Leave the game before it starts  
    /iam — 🎯 Guess your role

📬 <a href='https://t.me/Kepptix'>Feedback</a>

add_chat_button = ➕ Add chat

how_to_play_button = 📘 How to play?

feedback_button = 📩 Feedback

choose_lang = <b>Select language</b>

choosen_lang = ✅ You have chosen English

call_incorrect_user = ⚠️ This is not your button

timer_with_min = ⏳ <code>{ $min } min. { $sec } sec.</code>

timer_without_min = ⏳ <code>{ $sec } sec.</code>

join_game = 🕹 Game registration in progress

    🔢 Number of players: <code>{ $quan }</code><code>/</code><code>{ $max_quan }</code>

    ⏳ Time until start: <code>{ $time }</code>

join_game_button = 🔔 Join the game

join_game_reg = <b>🕹 Game registration in progress</b>

    🔢 Number of players: <code>{ $quan }</code><code>/</code><code>{ $max_quan }</code>  
    👤 Players:
    { $players }

    ⏳ Time until start: <code>{ $time }</code>

game_started = <b>🎮 The game has started!</b> 🧠

    📋 Role assignment order:  
    { $players }

    <i>Send your assigned roles to the bot in a private message</i>

game_already_started = ⚠️ Registration is over. The game is in progress.

you_joined = 🎉 You have joined the game! To leave, type /leave

already_joined = ✅ You are already registered for the game

neu_players_to_start = ❗️ Not enough players to start the game

game_stopped = <b>⛔️ The game has been stopped</b>

you_left = <b>👋 You have left the game</b>

you_dont_in_game = <b>❌ You are not in the game</b>

skip_stage_button = ⏩ Skip stage

you_already_skipped = ❌ You have already voted to skip this stage

stage_timer = <b>⏳ Time left in this stage <code>{ $remained }</code></b>

discuss_about_word = 💬 <b>Discuss which role to assign to player { $player }</b>

    ⏩ <b>Votes to skip stage:</b> <code>{ $skipped }</code><code>/</code><code>{ $need_to_skip }</code> 
    <b><i>⏳ Discussion stage time: <code>{ $time }</code></i></b>

role = { $br }<b>🎯 You suggested the role: <code>{ $role }</code></b>

suggested = { $br }<b>📌 Suggested roles:</b>
    <code>{ $roles }</code>

suggest_role = <b>🧩 Suggest a role for player { $player }</b>{ $suggested }{ $role }

    ⏩ <b>Votes to skip stage:</b> <code>{ $skipped }</code><code>/</code><code>{ $need_to_skip }</code> 
    <b><i>⏳ Suggestion stage time: <code>{ $time }</code></i></b>

    <i>To suggest a role — reply to this message</i>

cannot_skip_submission_stage_without_roles = ❌ You cannot skip the suggestion stage without suggesting at least one role

vote = { $br }<b>🗳 You voted for the role: <code>{ $vote }</code></b>

vote_word = <b>🗳 Vote for the role suggested for player { $player }</b>{ $vote }

    <i>⚖️ In case of a tie, the role will be chosen randomly from those with the highest number of votes</i>

    ⏩ <b>Votes to skip stage:</b> <code>{ $skipped }</code><code>/</code><code>{ $need_to_skip }</code> 
    <b><i>⏳ Voting time: <code>{ $time }</code></i></b>

cannot_skip_voting_stage_without_votes = ❌ You cannot skip the voting stage without any votes

you_voted = ✅ You voted for the role: <code>{ $vote }</code>

you_already_voted_it = 🔁 You have already voted for this option

next = { $br }➡️ <b>Next player: { $next_player }</b>

word_hidden = <b>🤫 Player { $player } has been assigned the role: <code>{ $role }</code></b>{ $next }

all_words_hidden = <b>🎭 All players have received their roles</b>

    { $roles }

questions_button = ❓ Questions

user_questions = ❓ Your questions

    { $questions }

not_questions = 🤔 You haven't asked any questions yet

back_button = Back

roles_hidden_game_started = 🧠 All players have been assigned roles. The game continues!

ask_question_player = 🧠 { $player }, <b>ask your question</b>!

    📊 <b>"Yes" answers:</b> <code>{ $now }</code><code>/</code><code>{ $max }</code>
    ✉️ <b><i>To ask a question, reply to this message</i></b>

    🧍‍♂️ <i>If there is only one player left, they can ask unlimited questions</i>
    
    🎯 <b>Guess the role with the command</b>: <code>/iam [Role]</code>
    ⚠️ <i>If your guess is incorrect, the turn passes to the next player</i>

    🧍‍♂️ Remaining players: { $last_players }

question_message = ❓ <b>Player { $player } asked a question:</b>

    💬 <code>{ $question }</code>

question_answer = ❓ <b>Question from player { $player }</b>:

    💬 <code>{ $question }</code>

    📣 <b>Answer:</b> <code>{ $answer }</code>

guessed_wrong_role = <b>❌ No, you are not <code>{ $role }</code>.  
    The turn passes to the next player.</b>

guessed_right_role = <b>✅ Correct! You are <code>{ $role }</code>!  
    The turn passes to the next player 🎉</b>

isnt_your_turn = ⛔️ <b>You can only guess your role during your turn!</b>

yes_answer = Yes ✅

no_answer = No ❌

none_answer = No answer

does_not_matter_answer = Doesn't matter. Ask another question 🤷

yes_button = ✅ Yes

no_button = ❌ No

does_not_matter_button = 🤷 Doesn't matter

game_ended = <b>🎉 The game is over!</b>

    <b>🧠 Player roles:</b>
    
    { $roles }
    <b>❓ Questions asked</b>

    { $questions }

chat_settings = ⚙️ <b>Chat settings
    
    💬 Title: <code>{ $title }</code>
    🆔 ID: <code>{ $id }</code>

    🗣 Language: <code>{ $language }</code>

    ⏱️ Game registration timer: { $timer }
    👥 Maximum players: <code>{ $max_quan }</code>
    
    💬 Discussion stage: <code>{ $discussing_stage }</code>
    🗳 Voting stage: <code>{ $voting_stage }</code>

    💬 Discussion stage time: { $discussing_time }
    🤔 Suggestion stage time: { $submission_time }
    🗳 Voting stage time: { $voting_time }
    
    ✅ Number of "Yes" answers to pass the turn: <code>{ $max_yes }</code></b>

discussing_stage_on = On ✅

discussing_stage_off = Off ❌

voting_stage_on = On ✅

voting_stage_off = Off ❌

language_button = 🗣 Language

timer_button = ⏱️ Game registration

max_quan_button = 👥 Maximum players

discussing_stage_button = 💬 Discussion stage

voting_stage_button = 🗳 Voting stage

discussing_time_button = 💬 Discussion

submission_time_button = 🤔 Suggestions

voting_time_button = 🗳 Voting

max_yes_button = ✅ "Yes" to pass turn

choose_lang_settings = <b>Select language

    Current: <code>{ $now }</code></b>

max_yes_choose = ✅ <b>How many "Yes" answers are required to pass the turn? 
    
    Current: <code>{ $max_yes }</code></b>

chat_timer_choose = ⏱️ <b>Select the game registration timer 
    
    Current: { $timer }</b>

discussing_time_choose = 💬 <b>Select the discussion stage duration 
    
    Current: { $time }</b>

submission_time_choose = <b>🤔 Select the suggestion stage duration 
    
    Current: { $time }</b>

voting_time_choose = 🗳 <b>Select the voting stage duration 
    
    Current: { $time }</b>

setting_choosen = You selected { $setting }

coming_soon = Coming soon

settings_active_game = ❌ <b>You cannot change settings during an active game</b>

game_ended_answer = ❌ This game has ended

top_wins = 🏆 <b>Most Wins</b>
    
    { $top }

top_total_games = 🎮 <b>Most Games Played</b>
    
    { $top }

top_most_questions = ❓ <b>Most Questions Asked in a Game</b>
    
    { $top }

top_less_questions = 🤔 <b>Fewest Questions Asked in a Game</b>
    
    { $top }

top_button_wins = 🏆 Wins

top_button_total_games = 🎮 Games

top_button_most_questions = ❓ Most Questions

top_button_less_questions = 🤔 Fewest Questions

not_available = N/A

user_personal_statistic = 🧾 <b>Your Personal Statistics</b>

    🎮 <b>Games Played:</b> <code>{ $games }</code>
    🏆 <b>Wins:</b> <code>{ $wins }</code>
    
    ❓ <b>Most Questions in a Game:</b> <code>{ $most_questions }</code>
    🤔 <b>Fewest Questions in a Game:</b> <code>{ $less_questions }</code>

user_chat_statistic = 🧾 <b>Your Chat Statistics</b>

    🎮 <b>Games Played:</b> <code>{ $games }</code>
    🏆 <b>Wins:</b> <code>{ $wins }</code>
    
    ❓ <b>Most Questions in a Game:</b> <code>{ $most_questions }</code>
    🤔 <b>Fewest Questions in a Game:</b> <code>{ $less_questions }</code>

user_personal_statistic_button = 👤 Personal Statistics

user_chat_statistic_button = 💬 Chat Statistics

not_your_button = ❌ This isn't your button

bot_blocked = ❌ { $username }, unblock the bot in your private chat to use it
