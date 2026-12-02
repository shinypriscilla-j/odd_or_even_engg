# odd_or_even_engg

Engineering repo. Specs come from the product-management repo
([even-and-odd-python](https://github.com/shinypriscilla-j/even-and-odd-python))
and are brought in per task branch with `git subtree`, so each branch carries only
the specs it needs.

## Starting a task

Run in Git Bash:

```bash
git checkout main && git pull
git checkout -b <task-number>

# API task: adds specs/api/api-design.md and specs/api/api-tasks.md
scripts/pull-specs.sh api AXW/C001/U001

# UI task: adds specs/ui/ui-design.md and specs/ui/ui-tasks.md
scripts/pull-specs.sh ui AXW/C001/U001
```

## Picking up spec changes

If PM updates the specs, run the same command again on your task branch. It merges
the new version into `specs/<api|ui>/`.

Don't edit files under `specs/` by hand. Ask PM to change them in the PM repo, then pull again.

## How it works

`scripts/pull-specs.sh` fetches the PM repo's `main` into your local clone, takes
only the `<unit>/<api|ui>-specs/` folder, and runs `git subtree add` (or `merge` on later
pulls) with `--squash` into `specs/<api|ui>/`. Only the spec files are committed here.
The PM repo's other files and history are never pushed.
