# Contributing

1. Say in a comment why a setting is there and what it can break. What it is called is
   visible already.
2. Write each object once. If a setting belongs to `APIServer/cluster`, it goes into the
   file that has that object.
3. Leave the namespaces of the platform out of every rule that can refuse something.
4. Use names that end in `.example` and addresses from 192.0.2.0/24.
5. Run `python3 tests/check.py`, and say in the pull request on which version of OpenShift
   you tried the change.

A new requirement goes into `pci-dss/requirement-mapping.md` and into the rows at the end
of `gui/index.html`. The check compares the two.
