package skills

import (
	"embed"
	"io/fs"
	"os"
	"path"
	"path/filepath"
	"strings"
)

// Built-in skills ship inside the phi binary and are seeded into the user's
// skills directory (~/.phi/skills) on startup, so that:
//
//   - the catalog lists them in any project (skills.LoadAll reads directories on
//     disk, and `skills://<name>/<file>` serves those same files);
//   - their scripts are real files the agent can run with bash — an embedded FS
//     alone would be readable but not runnable.
//
//go:embed builtin
var builtinSkillFS embed.FS

const (
	builtinSkillRoot = "builtin"
	// builtinMarkerFile records the plugin version that seeded a skill
	// directory. It is not a .md file, so the loader ignores it.
	builtinMarkerFile = ".builtin-version"
	// BuiltinVersion bumps when builtin/ changes. It is informational: seeding
	// never overwrites a file that already exists, so a user's edits survive
	// upgrades; deleting ~/.phi/skills/<name> re-seeds the shipped copy.
	BuiltinVersion = "1"
)

// BuiltinSkillNames returns the built-in skill directory names.
func BuiltinSkillNames() []string {
	entries, err := builtinSkillFS.ReadDir(builtinSkillRoot)
	if err != nil {
		return nil
	}
	names := make([]string, 0, len(entries))
	for _, e := range entries {
		if e.IsDir() {
			names = append(names, e.Name())
		}
	}
	return names
}

// BuiltinSkillFS exposes the embedded files of one built-in skill.
func BuiltinSkillFS(name string) fs.FS {
	sub, err := fs.Sub(builtinSkillFS, path.Join(builtinSkillRoot, name))
	if err != nil {
		return nil
	}
	return sub
}

// SeedBuiltinSkills writes every built-in skill into destRoot (~/.phi/skills).
//
// Existing files are never overwritten: a user who edited a built-in skill
// keeps their version, and an upgrade only adds files that are new. Removing
// the skill directory restores the shipped copy on the next start. The first
// seed also drops a version marker so `phi` can tell a shipped copy from an
// edited one.
func SeedBuiltinSkills(destRoot string) error {
	entries, err := builtinSkillFS.ReadDir(builtinSkillRoot)
	if err != nil {
		return err
	}
	for _, e := range entries {
		if !e.IsDir() {
			continue
		}
		src := path.Join(builtinSkillRoot, e.Name())
		if err := seedSkill(src, filepath.Join(destRoot, e.Name())); err != nil {
			return err
		}
	}
	return nil
}

func seedSkill(srcDir, destDir string) error {
	if err := os.MkdirAll(destDir, 0o755); err != nil {
		return err
	}
	err := fs.WalkDir(builtinSkillFS, srcDir, func(p string, d fs.DirEntry, walkErr error) error {
		if walkErr != nil {
			return walkErr
		}
		rel, err := filepath.Rel(filepath.FromSlash(srcDir), filepath.FromSlash(p))
		if err != nil {
			return err
		}
		target := filepath.Join(destDir, rel)
		if d.IsDir() {
			return os.MkdirAll(target, 0o755)
		}
		if _, err := os.Stat(target); err == nil {
			return nil // keep whatever is there (user edit or same bytes)
		}
		content, err := fs.ReadFile(builtinSkillFS, p)
		if err != nil {
			return err
		}
		if err := os.MkdirAll(filepath.Dir(target), 0o755); err != nil {
			return err
		}
		// Scripts stay executable where the filesystem has the concept.
		mode := os.FileMode(0o644)
		if ext := strings.ToLower(filepath.Ext(target)); ext == ".py" || ext == ".sh" || ext == ".ps1" {
			mode = 0o755
		}
		return os.WriteFile(target, content, mode)
	})
	if err != nil {
		return err
	}
	marker := filepath.Join(destDir, builtinMarkerFile)
	if _, err := os.Stat(marker); os.IsNotExist(err) {
		return os.WriteFile(marker, []byte(BuiltinVersion+"\n"), 0o644)
	}
	return nil
}
