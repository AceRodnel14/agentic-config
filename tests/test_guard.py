"""Smoke tests for the platform-std PreToolUse guard: pipe hook JSON in, check the decision."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

GUARD = Path(__file__).resolve().parents[1] / "adapters/claude/platform-std/scripts/guard.py"


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True)

    git("init", "-q", "-b", "main")
    git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "--allow-empty", "-m", "init")
    git("tag", "v1.0.0")
    git("checkout", "-q", "-b", "ai/topic")
    return tmp_path


def decision(command: str, cwd: Path, tool: str = "Bash", **tool_input: str) -> str:
    event = {"tool_name": tool, "tool_input": {"command": command, **tool_input}, "cwd": str(cwd), "session_id": "t"}
    out = subprocess.run(
        [sys.executable, str(GUARD)],
        input=json.dumps(event),
        capture_output=True,
        text=True,
        env={"AGENTIC_TRUSTED_HOST": "1", "PATH": "/usr/bin:/bin"},
        check=True,
    ).stdout
    return json.loads(out)["hookSpecificOutput"]["permissionDecision"] if out else "allow"


MR = "-o merge_request.create -o merge_request.target=main"


@pytest.mark.parametrize(
    "command",
    [
        "git push -u origin ai/topic",
        "git push",
        "git push origin HEAD",
        "git push -u origin ai/topic 2>&1 | tail -5",
        f'git push -u origin ai/topic {MR} -o merge_request.title="AI-ed: add thing"',
        "git push origin v1.0.0",
        "git push --tags",
        "git push origin --delete old-branch",
        'git commit -m "AI-ed: change"',
        'glab mr create --title "AI-ed: thing" --fill',
        "cat <<'EOF' > notes.md\nuse glab mr create to open MRs\nEOF",
    ],
)
def test_allowed(repo: Path, command: str) -> None:
    assert decision(command, repo) == "allow"


@pytest.mark.parametrize(
    "command",
    [
        "git push origin main",
        "git push origin HEAD:main",
        "git push -u origin feature/x",
        "git push origin ai/topic:wip/0.1.3",
        f"git push -u origin ai/topic {MR}",
        f'git push -u origin ai/topic {MR} -o merge_request.title="add thing"',
        'git commit -m "add thing"',
        'glab mr create --title "thing"',
        "glab mr create --fill",
        "glab mr merge 3",
    ],
)
def test_denied(repo: Path, command: str) -> None:
    assert decision(command, repo) == "deny"


def test_push_from_non_ai_branch_denied(repo: Path) -> None:
    subprocess.run(["git", "-C", str(repo), "checkout", "-q", "-b", "wip/0.1.3"], check=True)
    assert decision("git push -u origin HEAD", repo) == "deny"


def test_push_from_main_denied(repo: Path) -> None:
    subprocess.run(["git", "-C", str(repo), "checkout", "-q", "main"], check=True)
    assert decision("git push", repo) == "deny"


@pytest.mark.parametrize(
    "command",
    [
        "cat .substitute",
        "sed -n 1p ../repo/.substitute",
        "cp .substitute /tmp/x",
        "grep -rn --exclude=.substitute x . && cat .substitute",
        "grep -n pass .substitute --exclude=.substitute.sh",
    ],
)
def test_substitute_command_denied(repo: Path, command: str) -> None:
    assert decision(command, repo) == "deny"


@pytest.mark.parametrize(
    "command",
    [
        "cat .substitute.sh",
        "./.substitute.sh",
        'git commit -m "AI-ed: doc .substitute"',
        'git push -u origin ai/topic -o merge_request.description="explains .substitute"',
        "grep -rn --exclude=.substitute homelab .",
        "grep -rl --exclude .substitute --exclude-dir=.git homelab .",
        "rg -l -g '!.substitute' homelab",
        "git grep -l homelab -- . ':!.substitute'",
    ],
)
def test_substitute_script_allowed(repo: Path, command: str) -> None:
    assert decision(command, repo) == "allow"


@pytest.mark.parametrize("tool", ["Read", "Edit", "Write"])
def test_substitute_file_denied(repo: Path, tool: str) -> None:
    assert decision("", repo, tool=tool, file_path=str(repo / ".substitute")) == "deny"


def test_mnt_denied(repo: Path) -> None:
    assert decision("", repo, tool="Read", file_path="/mnt/c/Users/x.txt") == "deny"


@pytest.mark.parametrize(
    "command",
    [
        "kubectl apply -f app/",
        "kubectl -n web apply --dry-run=server -f app/",
        "kubectl --context prod delete pod x",
        "kubectl create deployment x --image=y --dry-run=client -o yaml",
        "kubectl config use-context prod",
        "kubectl auth reconcile -f rbac.yml",
        "sudo kubectl rollout restart deploy/x",
        "find . -name '*.yml' | xargs kubectl apply -f",
        "bash -c 'kubectl delete ns x'",
        "cat <<'EOF' > a.yml\nkind: Pod\nEOF\nkubectl apply -f a.yml",
        "helm install x ./chart",
        "helm upgrade --install x ./chart -n web",
        "helm uninstall x",
    ],
)
def test_cluster_change_denied(repo: Path, command: str) -> None:
    assert decision(command, repo) == "deny"


@pytest.mark.parametrize(
    "command",
    [
        "kubectl kustomize app/ | kubeconform -strict -summary -",
        "kubectl get pods -n web",
        "kubectl explain deployment.spec",
        "kubectl config view",
        "kubectl auth can-i list pods",
        "helm lint ./chart",
        "helm template x ./chart | kubeconform -summary -",
        "helm repo add bitnami https://charts.bitnami.com/bitnami",
        "grep -rn kubectl apply docs/",
        'git commit -m "AI-ed: never kubectl apply from here"',
        "cat <<'EOF' > notes.md\nkubectl apply -f app/\nEOF",
    ],
)
def test_cluster_read_only_allowed(repo: Path, command: str) -> None:
    assert decision(command, repo) == "allow"


def test_delete_outside_project_and_temp_denied(repo: Path) -> None:
    assert decision("rm -rf /etc/hosts", repo) == "deny"
    assert decision("rm -rf /tmp/*", repo) == "deny"
    assert decision("rm -f temp.txt", repo) == "allow"
    assert decision("rm -rf /tmp/my-run", repo) == "allow"
