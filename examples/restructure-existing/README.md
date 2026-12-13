# Restructure an existing project

This example shows the smallest useful restructure: a control page exists, but it does not point to a check artifact.

## Before

`before/` has a control page with a current step and a next action, but no check link.

```sh
dsw audit before
# exit 1: NO_CHECK_LINK
```

## After

`after/` adds the link and a latest check artifact.

```sh
dsw audit after
# exit 0
```

The change is one line in the control page plus one file:

```
- Last check: [checks/latest.md](checks/latest.md)
```

`checks/latest.md` contains the verdict, timestamp, and command. It is written by `dsw check`, not by hand.
