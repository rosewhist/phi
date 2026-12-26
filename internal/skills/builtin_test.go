package skills

import (
	"io/fs"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

// The built-in skill must parse as a skill (front matter + body) so the catalog
// can show it; a broken SKILL.md would silently disappear from the prompt.
func TestBuiltinSkillsParse(t *testing.T) {
	names := BuiltinSkillNames()
	if len(names) == 0 {
		t.Fatal("no built-in skills embedded")
	}
	want := "kp-pipeline"
	var found bool
	for _, n := range names {
		if n == want {
			found = true
		}
	}
	if !found {
		t.Fatalf("built-in skills %v do not include %q", names, want)
	}

	sub := BuiltinSkillFS(want)
	if sub == nil {
		t.Fatalf("BuiltinSkillFS(%q) = nil", want)
	}
	raw, err := fs.ReadFile(sub, SkillFileName)
	if err != nil {
		t.Fatalf("read embedded SKILL.md: %v", err)
	}
	// Parse through the same path users get: write to a temp root and load it.
	root := t.TempDir()
	if err := SeedBuiltinSkills(root); err != nil {
		t.Fatalf("SeedBuiltinSkills: %v", err)
	}
	list := LoadAll([]string{root})
	var got *Skill
	for _, s := range list {
		if DisplayName(s) == want {
			got = s
		}
	}
	if got == nil {
		t.Fatalf("seeded skills %v do not expose %q", len(list), want)
	}
	if got.Name != want {
		t.Errorf("Name = %q, want %q", got.Name, want)
	}
	if strings.TrimSpace(got.Description) == "" {
		t.Error("Description is empty: the catalog entry would be useless")
	}
	if strings.TrimSpace(got.Body) == "" {
		t.Error("Body is empty")
	}
	if string(raw) != mustRead(t, filepath.Join(root, want, SkillFileName)) {
		t.Error("seeded SKILL.md differs from the embedded copy")
	}

	// The prompt catalog is what makes the skill discoverable at all.
	catalog := ToPromptMarkdown(list)
	if !strings.Contains(catalog, want) {
		t.Errorf("prompt catalog does not mention %q:\n%s", want, catalog)
	}
	// A bundled script must be reachable through the documented URL form, which is
	// how the agent reads it before running it with bash.
	f, err := OpenURL(list, "skills://kp-pipeline/scripts/kpconfig.py")
	if err != nil {
		t.Fatalf("OpenURL(scripts/kpconfig.py): %v", err)
	}
	defer func() { _ = f.Close() }()
	head := make([]byte, 64)
	n, _ := f.Read(head)
	if !strings.Contains(string(head[:n]), "coding: utf-8") {
		t.Errorf("skills:// read returned unexpected content: %q", head[:n])
	}
}

// The skill ships runnable scripts; they must land on disk with their content,
// otherwise bash cannot run them.
func TestBuiltinSkillScriptsSeeded(t *testing.T) {
	root := t.TempDir()
	if err := SeedBuiltinSkills(root); err != nil {
		t.Fatalf("SeedBuiltinSkills: %v", err)
	}
	for _, rel := range []string{
		"scripts/run.py",
		"scripts/kpconfig.py",
		"scripts/mapping.py",
		"scripts/render_md.py",
		"scripts/CHAPTER_BRIEF.md",
	} {
		p := filepath.Join(root, "kp-pipeline", filepath.FromSlash(rel))
		info, err := os.Stat(p)
		if err != nil {
			t.Fatalf("seeded file missing: %v", err)
		}
		if info.Size() == 0 {
			t.Errorf("%s is empty", rel)
		}
	}
	if _, err := os.Stat(filepath.Join(root, "kp-pipeline", builtinMarkerFile)); err != nil {
		t.Errorf("version marker not written: %v", err)
	}
}

// Seeding runs on every startup, so it must be idempotent and must never
// clobber a user's edit of a shipped file.
func TestSeedBuiltinSkillsIsIdempotentAndKeepsEdits(t *testing.T) {
	root := t.TempDir()
	if err := SeedBuiltinSkills(root); err != nil {
		t.Fatalf("first seed: %v", err)
	}
	skill := filepath.Join(root, "kp-pipeline", SkillFileName)
	edited := "---\nname: kp-pipeline\ndescription: my edit\n---\n\ncustom body\n"
	if err := os.WriteFile(skill, []byte(edited), 0o644); err != nil {
		t.Fatal(err)
	}
	// A file the user deleted comes back on the next seed.
	removed := filepath.Join(root, "kp-pipeline", "scripts", "README.md")
	if err := os.Remove(removed); err != nil {
		t.Fatal(err)
	}
	if err := SeedBuiltinSkills(root); err != nil {
		t.Fatalf("second seed: %v", err)
	}
	if got := mustRead(t, skill); got != edited {
		t.Errorf("user edit was overwritten:\n%s", got)
	}
	if _, err := os.Stat(removed); err != nil {
		t.Errorf("deleted built-in file was not restored: %v", err)
	}
}

func mustRead(t *testing.T, path string) string {
	t.Helper()
	b, err := os.ReadFile(path)
	if err != nil {
		t.Fatalf("read %s: %v", path, err)
	}
	return string(b)
}
