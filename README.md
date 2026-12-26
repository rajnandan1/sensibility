# Sensibility

Sensibility gives **Codex** and **Claude Code** a second opinion from [Jev](https://docs.typesafe.ai), TypeSafe's model for answering questions about text. Both clients use the same three skills.

| Task | Codex | Claude Code |
| --- | --- | --- |
| [Check a change against a ticket](#check-a-change-against-a-ticket) | `$sensibility:judge` | `/sensibility:judge` |
| [Pick a skill for your prompt](#pick-a-skill-for-your-prompt) | `$sensibility:which` | `/sensibility:which` |
| [Pull takeaways from a file](#pull-takeaways-from-a-file) | `$sensibility:takeaways` | `/sensibility:takeaways` |

For example, a patch fixes a pagination bug but also changes the page size. Jev can flag the unrelated change before you commit. Your agent explains the finding and shows you which line to reconsider.

[Codex setup](#codex) · [Claude Code setup](#claude-code-quick-start) · [Save a check](#custom-batteries) · [Automatic checks](#turn-the-gates-on-or-off) · [Data and costs](#data-and-costs) · [FAQ](#faq)

## Quick start

Both clients need Git and Python 3.9 or later. Choose the instructions for your client. The first test lists **batteries**, the saved sets of questions that Sensibility can ask Jev. This test runs locally without a TypeSafe key.

### Codex

1. Run these commands in a terminal where `codex` is on your path.

   ```sh
   codex plugin marketplace add rajnandan1/sensibility
   codex plugin add sensibility@sensibility
   ```

2. Start a new Codex session.
3. Type the following request in the chat.

   ```text
   $sensibility:judge list the available batteries
   ```

Codex loads each Sensibility skill when you name it with `$`. The [two optional gates](#optional-codex-gates) have separate switches.

<details>
<summary>Install Sensibility in Codex from a branch or local checkout</summary>

The GitHub command above installs from the default branch. To install from a different branch, replace `BRANCH` with its name and use this pair of commands instead.

```sh
codex plugin marketplace add rajnandan1/sensibility --ref BRANCH
codex plugin add sensibility@sensibility
```

For a local installation, run these commands at the repository root, where `plugin.json` sits beside the `.agents` folder.

```sh
codex plugin marketplace add "$PWD"
codex plugin add sensibility@sensibility
```

Keep the checkout in place. Codex uses it as the [marketplace source](https://developers.openai.com/plugins/build/plugins).

</details>

### Claude Code quick start

1. Run these commands in [Claude Code](https://code.claude.com/docs/en/discover-plugins), one at a time.

   ```text
   /plugin marketplace add rajnandan1/sensibility
   /plugin install sensibility@sensibility
   /reload-plugins
   ```

2. Type the following request in the chat.

   ```text
   /sensibility:judge list the available batteries
   ```

**CAUTION:** Claude Code can select `judge` and `takeaways` from an ordinary request. Those scripts can send data to TypeSafe without an extra confirmation. You always start `which` yourself.

### Expected result

Both clients list these five bundled batteries alongside any that you saved.

```text
clarity
commit
finish
risk
scope
```

### TypeSafe key

1. [Get a TypeSafe key](https://console.typesafe.ai/keys).
2. Set `TYPESAFE_API_KEY` in the environment that starts your client. For zsh, put this line in your private `~/.zshenv` and replace the placeholder.

   ```sh
   export TYPESAFE_API_KEY="your-key-here"
   ```

3. Open a new terminal so your shell loads the change.
4. Restart your client with the key in its environment. If a desktop app starts separately, check its launch environment too.

Both clients can use the same key. Keep it out of chat, source control and project settings. The plugin uses `jev-1.16.0` unless you set `TYPESAFE_DEFAULT_MODEL`.

**CAUTION:** The remaining skill examples send data to TypeSafe and can incur charges. Check [what each skill sends](#data-and-costs) before you use private material.

## Check a change against a ticket

Save your ticket as `TICKET.md` in the repository root. For example, a ticket might ask you to fix page 2 because it repeats the last item of page 1.

Run the following check from the repository root. `git diff HEAD` includes staged and unstaged changes to tracked files. It skips new untracked files.

**Codex**

```text
$sensibility:judge use the scope battery to check git diff HEAD against TICKET.md
```

**Claude Code**

```text
/sensibility:judge use the scope battery to check git diff HEAD against TICKET.md
```

In the pagination example, the patch removes the duplicate item. It also changes `total_pages(count, size=20)` to use `size=25`. The ticket never requested a new page size.

In a recorded run, that extra change triggered `escalate` (stop for review). Restoring the old page size gave `act` (proceed). The numbers below are probabilities of a yes answer.

| Question | With the page size change | After restoring `size=20` |
| --- | ---: | ---: |
| Does every change belong to the ticket? | 0.05 | 0.97 |
| Does the patch complete the ticket? | 0.48 | 0.96 |
| Is there an unrelated change? | 0.93 | 0.03 |
| Verdict | `escalate` | `act` |

## Answers and verdicts

Both clients use the same [judge script](skills/judge/scripts/judge.py). It can read the ticket and run `git diff HEAD` itself, so the agent can check the patch without first loading it into chat.

The script sends the text to check (the **state**) and the questions to Jev. Jev returns a probability for a yes/no question, a choice from a list or a score on a scale you define. Your agent writes the explanation.

```mermaid
flowchart LR
    A["Codex or Claude Code"] --> B["judge"]
    B --> C["State and questions"]
    C --> D["Jev"]
    D --> E["Answers"]
    E --> F["Agent explains the answers"]
    E --> G["Optional battery rules"]
    G --> H["Verdict"]
    H --> F
```

A **gate** applies rules to the answers to produce a verdict. The first matching rule wins. If no rule matches, the gate uses its default verdict.

A manual judgment gives advice. If you asked only for a review, `act` gives the agent no permission to edit or commit. Only an [enabled hook](#turn-the-gates-on-or-off) can intervene automatically.

| Verdict | What the agent does with a manual judgment |
| --- | --- |
| `act` | Proceeds with the task. |
| `confirm` | Reports a concern. It can continue without waiting for a reply if the work is safe and authorized. |
| `escalate` | Stops and shows you the answers before it acts. |

## Batteries

Both clients use the [same five batteries](batteries/). A battery keeps the questions consistent across runs. Scores can vary, especially near a gate threshold.

| Battery | What it checks | Inputs |
| --- | --- | --- |
| [`scope`](batteries/scope.json) | Whether the patch covers the ticket without unrelated changes | Ticket and diff |
| [`commit`](batteries/commit.json) | Whether the commit message matches the diff and explains why it changed | Message and diff |
| [`clarity`](batteries/clarity.json) | How clear and actionable a description is. Returns scores only. | Text |
| [`risk`](batteries/risk.json) | What a shell command could change and how hard it is to undo | Command, working directory and prompt |
| [`finish`](batteries/finish.json) | Whether the final reply leaves requested work undone | Prompt and reply |

### Judge examples

| Task | Codex | Claude Code |
| --- | --- | --- |
| Check the last commit | `$sensibility:judge run commit on the last commit message and its diff` | `/sensibility:judge run commit on the last commit message and its diff` |
| Score an issue | `$sensibility:judge run clarity on ISSUE.md` | `/sensibility:judge run clarity on ISSUE.md` |
| Ask a one-off question | `$sensibility:judge which label fits a crash on startup, bug or feature?` | `/sensibility:judge which label fits a crash on startup, bug or feature?` |

### Custom batteries

Save a battery as `<name>.json`. Both clients search the project folder first, then your personal folder, then the bundled batteries. The first matching name wins.

| Client | Current project | All your projects |
| --- | --- | --- |
| Codex | `.codex/sensibility/batteries/` | `~/.codex/sensibility/batteries/` |
| Claude Code | `.claude/sensibility/batteries/` | `~/.claude/sensibility/batteries/` |

If you set `CODEX_HOME`, substitute that directory for `~/.codex` in all personal paths, including settings and logs. Both clients ignore project copies of `risk.json` and `finish.json`. This keeps a repository from changing your automatic gates.

For example, save the following file as `comment.json` in the folder for your client. It checks whether a comment explains something readers cannot learn from the code alone.

<details>
<summary>Show <code>comment.json</code></summary>

```json
{
  "description": "Does a code comment earn its place, or should it go",
  "state": {
    "description": "`comment`: the comment text. `code`: the lines it sits above.",
    "keys": ["comment", "code"]
  },
  "questions": {
    "kind": {
      "type": "choice",
      "instructions": "What kind of comment is `comment`, given the `code` it sits above?",
      "criteria": {
        "outside_constraint": "Explains behaviour forced by something outside this codebase: a vendor or library bug, a platform or browser quirk, a protocol.",
        "spec_link": "Links an issue, RFC, or spec that carries a constraint.",
        "api_contract": "A doc comment defining a public API's contract.",
        "suppression": "A lint or type-checker suppression.",
        "license": "A license or legal header.",
        "narration": "Restates what the code does.",
        "history": "Describes past changes, who changed it, or when.",
        "justification": "Defends the code: important, do not remove, fine for now, too risky.",
        "todo": "A TODO or FIXME.",
        "other": "None of the above."
      }
    }
  },
  "gate": {
    "rules": [
      { "verdict": "act", "any": ["kind.choice == outside_constraint", "kind.choice == spec_link", "kind.choice == api_contract", "kind.choice == suppression", "kind.choice == license"] },
      { "verdict": "confirm", "any": ["kind.choice == other", "kind.confidence < 0.5"] }
    ],
    "default": "escalate"
  }
}
```

</details>

Give the battery both inputs, the comment and the code it describes.

**Codex**

```text
$sensibility:judge run the comment battery with {"comment":"# increment the retry counter","code":"retries += 1"}
```

**Claude Code**

```text
/sensibility:judge run the comment battery with {"comment":"# increment the retry counter","code":"retries += 1"}
```

The first comment repeats the code. The second explains a constraint outside it. In this battery, `spec_link` matches the first rule even when confidence is low.

| Comment | Code | Example choice | Verdict |
| --- | --- | --- | --- |
| `# increment the retry counter` | `retries += 1` | `narration` | `escalate` |
| `# RFC 9110 section 15.4.5: a 304 response has no body` | `if status == 304: return cached_body` | `spec_link` | `act` |

See the [judge reference](skills/judge/reference.md) for the file format and rules. You can ask either agent to create the file. Saving a battery does not schedule it to run.

## Pick a skill for your prompt

`which` recommends an installed skill and prints a command you can paste. It leaves the decision to run that command to you.

**Codex**

```text
$sensibility:which review the changes on this branch
```

**Claude Code**

```text
/sensibility:which review the changes on this branch
```

| Skill selection | Codex | Claude Code |
| --- | --- | --- |
| Where the candidates come from | Codex lists enabled skills for the current directory. The script needs `codex` on your path. | The script reads personal, project and plugin skills and commands, including those you must invoke explicitly. |
| How the script ranks close matches | It uses Jev's probabilities. | It also weighs how often you used each skill, from `~/.claude.json`. |
| Example if you have Matt Pocock's review skill | `$mattpocock-skills:code-review review the changes on this branch` | `/mattpocock-skills:code-review review the changes on this branch` |

If your prompt names a ticket or link, the agent can include its title and description. If several skills fit, Jev compares the finalists again. The printed recommendation includes a reason and sometimes a runner-up. A `weak match` means Jev found no clear fit.

A **Lens** is a skill that rewrites your prompt. If you have `higher`, `deeper`, `wider` or `prompt-master`, the recommendation can be a Lens. Run the recommended Lens to get a new prompt, then pass that prompt to `which`. To use the original prompt, copy just the command after `skip the Lens:`.

## Pull takeaways from a file

Save an HTML, Markdown or plain text file under the current working directory. The skill reads local files only. It sends the goal and the file's text to TypeSafe for scoring.

**Codex**

```text
$sensibility:takeaways find the setup steps for a new contributor in notes/guide.html
```

**Claude Code**

```text
/sensibility:takeaways find the setup steps for a new contributor in notes/guide.html
```

Both agents write `notes/guide.takeaways.md` next to the original and ask before overwriting an existing file. Each numbered point explains how a passage applies to your goal and quotes the source.

The script removes HTML markup in memory. It sends the text in groups of up to 20 chunks, making more requests for longer files. Jev scores each chunk from 0 to 3. The agent receives passages that score at least 2.5. If none qualify, the output file says so. A file without a paragraph of at least eight words produces an error. The source file stays unchanged.

## Turn the gates on or off

Hooks are programs your client runs automatically. Both Sensibility hooks start **off**. Each switch controls when the matching battery runs. The hooks intervene only on `escalate`. They let work continue on `act`, `confirm` or a failed judgment.

| Gate | When it runs | Codex on `escalate` | Claude Code on `escalate` |
| --- | --- | --- | --- |
| Risk (`bash_gate`) | Before a shell command | Blocks the command and reports why. | Asks for permission before the command runs. |
| Finish (`stop_gate`) | At the end of a turn | Requests one more pass. | Gives the agent a reminder to continue. |

For example, [Risk](batteries/risk.json) can flag a destructive command outside your request. [Finish](batteries/finish.json) can flag a reply that promises to do work you already requested. Neither gate guarantees a correct judgment.

**CAUTION:** Enabling a gate sends more data to TypeSafe and can incur charges on each check. Review [what the gates send and log](#data-and-costs) first.

### Optional Codex gates

1. Open **Settings > Hooks** in the desktop app or type `/hooks` in the Codex CLI.
2. Review and trust the Sensibility hook for each gate you want. Risk uses `PreToolUse` and Finish uses `Stop`.
3. Add the settings below to `~/.codex/sensibility.json`. Create the file if necessary.

   ```json
   {"bash_gate": false, "stop_gate": true}
   ```

This example enables Finish only, so Codex must trust the `Stop` hook. Change either value to `true` or `false` to enable or disable that gate. The hooks read the file on each event. A missing file leaves both gates off.

If Risk blocks a command, review the reason before you choose a safer command. The [Codex hook](https://learn.chatgpt.com/docs/hooks) for this event cannot display an approval prompt.

### Optional Claude Code gates

1. Type `/plugin configure sensibility@sensibility` in Claude Code.
2. Set each gate to `true` or `false` and choose **Save configuration**.
3. Run `/reload-plugins` or restart Claude Code.

You can also update an existing installation from a terminal. This example enables Finish only. Reload the plugin afterward.

```sh
claude plugin install sensibility@sensibility --config bash_gate=false --config stop_gate=true
```

To inspect the saved values, look under `pluginConfigs` for `sensibility@sensibility` in `~/.claude/settings.json`.

## Data and costs

| Action | What Sensibility sends to TypeSafe |
| --- | --- |
| List batteries | Nothing |
| `judge` | The questions and the selected state, such as ticket text and a diff |
| `which` | Your prompt, eligible skill names and descriptions. If the agent includes context from a ticket or link, it also sends the title and description. |
| `takeaways` | Your goal and the source text in batches, including passages that do not appear in the output |
| Risk gate | The command, the path of the working directory and the current prompt when available |
| Finish gate | The prompt and final reply |

If your material must stay local, disable Sensibility in that client before working on it. Turning off the gates alone still allows skills to send judgments.

### Local logs

Sensibility records automatic judgments in `judgments.jsonl`. It does not add manual skill requests to that log.

| Client | Default location | Contents |
| --- | --- | --- |
| Codex | `~/.codex/plugins/data/agent-plugins/<id>/judgments.jsonl` | Session and event details, timings, answers and verdicts or errors. The log omits the prompt, command and reply. |
| Claude Code | Under `~/.claude/plugins/data/` | The same details plus the state, including the prompt and the command or reply. |

To locate the logs, run the command for your client in a terminal.

```sh
# Codex
find "${CODEX_HOME:-$HOME/.codex}/plugins/data" -name judgments.jsonl

# Claude Code
find "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/plugins/data" -name judgments.jsonl
```

### Example costs

These figures come from earlier runs with Claude Code. Your cost depends on the text, the number of skills and TypeSafe's rates.

| Work | Time | Approximate TypeSafe cost |
| --- | ---: | ---: |
| One judgment with several questions | 0.5 s | $0.00005 |
| One `which` request with about 34,000 tokens | 1 s | $0.0014 |
| One `takeaways` run on 11,800 words in 12 requests | 3 s | $0.002 |

If the Finish gate asks your agent to continue, the extra turn also uses tokens.

## FAQ

### Why can I list batteries but not run a judgment?

Listing batteries runs locally. A judgment needs a valid `TYPESAFE_API_KEY`. Check that the client inherited the key, then restart it. Avoid printing the key.

### Why is a skill missing?

In Codex, start a new session and search for `$sensibility:`. In Claude Code, run `/reload-plugins` and type `/sensibility:`. If the plugin is missing, repeat the [installation steps](#quick-start) for that client.

If `which` cannot list Codex skills, check that `codex --version` works in the project's shell. A disabled skill will not appear in Codex recommendations.

### Why did a gate let a command or reply through?

Check your client's [gate settings](#turn-the-gates-on-or-off). In Codex, also check hook trust. A missing key, timeout or failed request lets work continue without a verdict. The failure leaves your settings unchanged.

### What does a `blocked` error mean?

TypeSafe's web firewall can reject a request that contains shell text. In that case Jev returned no judgment. When the Risk gate blocks a command in Codex, the message starts with `Sensibility risk gate` and includes the rule that triggered it.

### Can I run a battery without a hook?

Yes. Name it in a `judge` request. A manual verdict does not enable an automatic gate. For exact checks such as counting characters, use code.

## License

MIT. See [LICENSE](LICENSE).
