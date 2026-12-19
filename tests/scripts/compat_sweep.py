#!/usr/bin/env python3
"""Guard the compatibility sweep's private inputs and outputs (COMP-05).

The sweep reads a fixed private corpus and writes a private ledger. Neither may resolve into the
tracked tree: a symlink, a `..` component or a plain path can all point back at a committed file.
`require_private_output` resolves the path, asks Git whether it is ignored, and refuses a path
inside the work tree that Git does not ignore. `require_private_input` refuses a symlink, a path
outside the corpus and anything that is not a regular file.

`--self-test --privacy` builds a temporary Git repository with one tracked file and a `private/`
ignore rule and plants the tracked, ignored, outside, symlink and `..` cases. The guard is pure
path/Git logic; it starts no core and reads no cart.

Corpus enumeration, the per-cart sweep and the no-lost-rung ratchet are later plans.
"""
import argparse, pathlib, subprocess, sys, tempfile


class PrivacyError(Exception):
    pass


def _is_relative_to(path, root):
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _work_tree(repo):
    """Return the resolved Git work tree for `repo`, or None when Git does not name one."""
    result = subprocess.run(["git", "-C", str(repo), "rev-parse", "--show-toplevel"],
                            capture_output=True, text=True, check=False)
    if result.returncode != 0:
        return None
    top = result.stdout.strip()
    return pathlib.Path(top).resolve() if top else None


def require_private_output(path, repo):
    """Resolve an output path and refuse it when it is inside the work tree but not ignored."""
    resolved = pathlib.Path(path).resolve()
    repo = pathlib.Path(repo).resolve()
    work_tree = _work_tree(repo)
    if work_tree is None:
        # No Git means no ignore rules to prove the path private; refuse only inside the tree.
        if _is_relative_to(resolved, repo):
            raise PrivacyError("output path is inside a tree without Git ignore rules")
        return resolved
    if not _is_relative_to(resolved, work_tree):
        return resolved
    ignored = subprocess.run(["git", "-C", str(work_tree), "check-ignore", "-q", str(resolved)],
                             capture_output=True, check=False)
    if ignored.returncode != 0:
        raise PrivacyError("output path is inside the tracked tree and is not ignored")
    return resolved


def require_private_input(path, corpus_dir):
    """Resolve a corpus file and refuse a symlink, an escape or a non-regular file."""
    source = pathlib.Path(path)
    if source.is_symlink():
        raise PrivacyError("input path is a symlink")
    resolved = source.resolve()
    corpus = pathlib.Path(corpus_dir)
    if corpus.is_symlink():
        raise PrivacyError("corpus directory is a symlink")
    corpus_resolved = corpus.resolve()
    if not _is_relative_to(resolved, corpus_resolved):
        raise PrivacyError("input path is outside the corpus")
    if resolved == corpus_resolved or not resolved.is_file():
        raise PrivacyError("input path is not a regular file")
    return resolved


def self_test():
    controls = 0

    def require(condition, message):
        nonlocal controls
        if not condition:
            raise AssertionError(message)
        controls += 1

    def refuses(call, label):
        nonlocal controls
        try:
            call()
        except PrivacyError:
            controls += 1
        else:
            raise AssertionError("%s was allowed" % label)

    def allows(call, label):
        nonlocal controls
        try:
            call()
        except PrivacyError as error:
            raise AssertionError("%s was refused: %s" % (label, error))
        controls += 1

    try:
        with tempfile.TemporaryDirectory() as temporary:
            root = pathlib.Path(temporary)
            repo = root / "repo"
            repo.mkdir()
            (repo / ".gitignore").write_text("private/\n")
            (repo / "tracked.txt").write_text("tracked\n")
            subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True,
                           capture_output=True)
            (repo / "private").mkdir()
            corpus = root / "corpus"
            corpus.mkdir()
            cart = corpus / "cart.gb"
            cart.write_bytes(b"authored")
            outside = root / "outside.json"

            # 1. A tracked output path is refused.
            refuses(lambda: require_private_output(repo / "tracked.txt", repo),
                    "a tracked output path")
            # 2. An ignored output path is allowed.
            ignored = repo / "private" / "out.json"
            require(require_private_output(ignored, repo) == ignored.resolve(),
                    "an ignored output path did not resolve")
            # 3. An outside output path is allowed.
            require(require_private_output(outside, repo) == outside.resolve(),
                    "an outside output path did not resolve")
            # 4. A symlink into the tracked tree is refused.
            link = repo / "link.json"
            try:
                link.symlink_to(repo / "tracked.txt")
            except OSError:
                link = None
            if link is not None:
                refuses(lambda: require_private_output(link, repo),
                        "a symlink into the tracked tree")
            else:
                print("compat-sweep symlink-unavailable: using the escaping path as the control")
                refuses(lambda: require_private_output(repo / "private" / ".." / "tracked.txt",
                                                       repo), "a symlink substitute")
            # 5. A `..` path that resolves into the tracked tree is refused.
            refuses(lambda: require_private_output(repo / "private" / ".." / "tracked.txt", repo),
                    "a .. escape into the tracked tree")

            # Input controls: a regular corpus file is allowed; an escape, a symlink and a
            # directory are refused.
            allows(lambda: require_private_input(cart, corpus), "a regular corpus file")
            refuses(lambda: require_private_input(outside, corpus),
                    "an input outside the corpus")
            refuses(lambda: require_private_input(corpus / ".." / "outside.json", corpus),
                    "a .. input escape")
            refuses(lambda: require_private_input(corpus, corpus), "a corpus directory input")
            link_in = corpus / "link.gb"
            try:
                link_in.symlink_to(cart)
            except OSError:
                link_in = None
            if link_in is not None:
                refuses(lambda: require_private_input(link_in, corpus), "a symlinked input")
            else:
                print("compat-sweep symlink-unavailable: using the escaping input as the control")
                refuses(lambda: require_private_input(corpus / ".." / "outside.json", corpus),
                        "a symlinked input substitute")
    except AssertionError as error:
        print("compat-sweep self-test FAIL %s" % error)
        return 1
    print("compat-sweep self-test pass controls=%d" % controls)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--privacy", action="store_true",
                        help="run the planted-path privacy controls with --self-test")
    args = parser.parse_args(argv)
    if not args.self_test:
        parser.error("--self-test is required")
    if not args.privacy:
        parser.error("--self-test requires --privacy (the only control group in this plan)")
    return self_test()


if __name__ == "__main__":
    sys.exit(main())
