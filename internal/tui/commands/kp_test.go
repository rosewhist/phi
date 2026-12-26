package commands

import (
	"testing"

	"github.com/stretchr/testify/assert"
	"github.com/stretchr/testify/require"

	"github.com/pulseaiclub/phi/internal/components/toast"
	"github.com/pulseaiclub/phi/internal/tui/controller"
)

// stubKpComposer records the composer calls /kp makes.
type stubKpComposer struct {
	skills  []string
	appends []string
}

func (s *stubKpComposer) AddPendingSkill(name string) { s.skills = append(s.skills, name) }
func (s *stubKpComposer) AppendInput(text string)     { s.appends = append(s.appends, text) }

func TestKpCommandRegistersSlashAndPalette(t *testing.T) {
	r := NewCommandRegistry()
	kp := NewKpCommands(nil, &stubKpComposer{}, &stubInitSubmitter{})
	kp.Register(r)

	cmds := r.SlashCommands()
	require.Len(t, cmds, 1)
	assert.Equal(t, "kp", cmds[0].Name)
	assert.True(t, cmds[0].Slash)
	// A trailing space keeps the composer open so `chapter 4` can be typed after it.
	assert.Equal(t, "/kp ", r.LookupInsert("kp"))

	// Typing "/kp" in the composer opens the slash menu from FilterSlash, so the
	// command has to show up there with a description worth reading.
	menu := r.FilterSlash("kp")
	require.Len(t, menu, 1)
	assert.Equal(t, "kp", menu[0].Path)
	assert.Contains(t, menu[0].Description, "kp-pipeline")
	assert.NotEmpty(t, r.FilterSlash(""), "the bare / list must stay populated")

	// The same name is a Ctrl+K entry, with the runnable jobs as a submenu.
	pal := r.BuildPalette(NewContext(controller.NewBus(nil)))
	require.Len(t, pal, 1)
	assert.Equal(t, "kp-pipeline", pal[0].Noun)
	assert.Equal(t, "kp-pipeline", pal[0].SubmenuTitle)
	require.Len(t, pal[0].Submenu, 4)
	assert.Equal(t, "kp-doctor", pal[0].Submenu[0].ID)
	assert.Equal(t, "kp-mapping", pal[0].Submenu[1].ID)
	assert.Equal(t, "kp-chapter", pal[0].Submenu[2].ID)
	assert.Equal(t, "kp-all", pal[0].Submenu[3].ID)
}

func TestKpRunSubmitsPromptAndAttachesSkill(t *testing.T) {
	bus := controller.NewBus(nil)
	sub := &stubInitSubmitter{}
	comp := &stubKpComposer{}
	kp := NewKpCommands(bus, comp, sub)

	kp.Run([]string{"mapping"})

	require.NotEmpty(t, sub.prompt)
	assert.Contains(t, sub.prompt, "skills://kp-pipeline/SKILL.md", "the turn must point at the skill")
	assert.Contains(t, sub.prompt, "python run.py mapping")
	assert.Equal(t, []string{"kp-pipeline"}, comp.skills,
		"attaching the skill makes the agent read SKILL.md before answering")

	toasts := drainInitToasts(bus)
	require.Len(t, toasts, 1)
	assert.Equal(t, toast.ToastSuccess, toasts[0].Kind)
	assert.Contains(t, toasts[0].Message, "mapping")
}

// The bare command has no job name, so the prompt has to lay out the order.
func TestKpRunWithoutArgsDescribesTheWholeFlow(t *testing.T) {
	sub := &stubInitSubmitter{}
	NewKpCommands(controller.NewBus(nil), &stubKpComposer{}, sub).Run(nil)

	assert.Contains(t, sub.prompt, "python run.py doctor")
	assert.Contains(t, sub.prompt, "python run.py mapping")
	assert.Contains(t, sub.prompt, "python run.py chapter N")
}

func TestKpRunChapterKeepsTheChapterNumber(t *testing.T) {
	sub := &stubInitSubmitter{}
	NewKpCommands(controller.NewBus(nil), &stubKpComposer{}, sub).Run([]string{"chapter", "4"})

	assert.Contains(t, sub.prompt, "python run.py chapter 4")
	assert.Contains(t, sub.prompt, "agent_spawn", "a chapter's content goes to a sub-agent")
	assert.Contains(t, sub.prompt, "CHAPTER_BRIEF.md")
}

// A job nobody special-cased is still passed through verbatim.
func TestKpRunUnknownJobPassesThrough(t *testing.T) {
	sub := &stubInitSubmitter{}
	NewKpCommands(controller.NewBus(nil), &stubKpComposer{}, sub).Run([]string{"all"})

	assert.Contains(t, sub.prompt, "python run.py all")
}

func TestKpRunRefusesWhileBusy(t *testing.T) {
	bus := controller.NewBus(nil)
	sub := &stubInitSubmitter{busy: true}
	comp := &stubKpComposer{}
	NewKpCommands(bus, comp, sub).Run([]string{"doctor"})

	assert.Empty(t, sub.prompt, "a busy agent must not receive the prompt")
	assert.Empty(t, comp.skills, "and the skill must not be attached to someone else's turn")
	toasts := drainInitToasts(bus)
	require.Len(t, toasts, 1)
	assert.Equal(t, toast.ToastWarning, toasts[0].Kind)
}

func TestKpRunWithoutSubmitterOrComposer(t *testing.T) {
	// Partial test wiring: no submit surface must not panic, and a missing
	// composer must not swallow the submit.
	NewKpCommands(controller.NewBus(nil), nil, nil).Run([]string{"doctor"})
	sub := &stubInitSubmitter{}
	NewKpCommands(controller.NewBus(nil), nil, sub).Run([]string{"doctor"})
	assert.Contains(t, sub.prompt, "python run.py doctor")
}

// The chapter row has to leave the command in the composer for the user to
// finish — guessing a chapter number would run the wrong chapter.
func TestKpPaletteChapterRowFillsComposer(t *testing.T) {
	comp := &stubKpComposer{}
	sub := &stubInitSubmitter{}
	kp := NewKpCommands(controller.NewBus(nil), comp, sub)

	pal := kp.paletteCommand()
	chapter := pal.Submenu[2]
	chapter.Run()

	assert.Equal(t, []string{"/kp chapter "}, comp.appends)
	assert.Empty(t, sub.prompt, "an unfinished command must not submit")

	// The other rows submit straight away.
	pal.Submenu[1].Run()
	assert.Contains(t, sub.prompt, "python run.py mapping")
}
