package commands

import (
	"strings"
	"time"

	"github.com/pulseaiclub/phi/internal/components/palette"
	"github.com/pulseaiclub/phi/internal/components/toast"
	"github.com/pulseaiclub/phi/internal/tui/controller"
)

// kpSkillName is the built-in skill the /kp command drives. Its scripts ship
// inside the binary and are seeded into ~/.phi/skills on startup.
const kpSkillName = "kp-pipeline"

// kpComposer is the composer surface the kp-pipeline entry drives: attaching the
// skill makes the agent read SKILL.md first, AppendInput fills a command the
// user still has to finish (the chapter number).
type kpComposer interface {
	AddPendingSkill(name string)
	AppendInput(text string)
}

// KpCommands owns /kp (and the Ctrl+K entry of the same name): it starts the
// built-in kp-pipeline skill for a course-material job — the knowledge-point ↔
// page mapping table, one chapter's structured description, or the environment
// check. Like /init it rides the normal submit path, so the run is an ordinary
// agent turn with the usual tools and transcript.
type KpCommands struct {
	Bus       *controller.Bus
	Submitter promptSubmitter
	composer  kpComposer
}

// NewKpCommands builds the /kp handler. composer may be nil in partial test
// wiring; the command still submits, it just cannot pre-fill the composer.
func NewKpCommands(bus *controller.Bus, composer kpComposer, submitter promptSubmitter) *KpCommands {
	return &KpCommands{Bus: bus, Submitter: submitter, composer: composer}
}

// Register wires /kp and its palette entry into r.
func (k *KpCommands) Register(r *CommandRegistry) {
	r.Register(Command{
		Name:        "kp",
		Description: "Course material → knowledge points (kp-pipeline) — /kp [doctor|mapping|chapter N|all]",
		Slash:       true,
		Insert:      "/kp ",
		Run: func(_ Context, args []string) {
			k.Run(args)
		},
		// The palette row opens a submenu of the jobs people actually run, so a
		// job that needs no arguments is one Enter away and the chapter job
		// pre-fills the command instead of guessing a chapter number.
		Build: func(Context) palette.PaletteCommand {
			return k.paletteCommand()
		},
	})
}

// Run submits the kp-pipeline prompt for args ("" means "work it out from the
// materials at hand").
func (k *KpCommands) Run(args []string) {
	if k.Submitter == nil {
		return // no submit surface in this wiring (partial test stubs)
	}
	if k.Submitter.IsBusy() {
		k.toast("Cannot run /kp while a reply or command is running", toast.ToastWarning)
		return
	}
	job := strings.TrimSpace(strings.Join(args, " "))
	if k.composer != nil {
		// Attach the skill so the turn starts with the "read this skill first"
		// instruction; the prompt below then only carries the job itself.
		k.composer.AddPendingSkill(kpSkillName)
	}
	k.Submitter.Submit(buildKpPrompt(job))
	k.toast("kp-pipeline: "+kpJobLabel(job), toast.ToastSuccess)
}

// paletteCommand builds the Ctrl+K row: a submenu of the runnable jobs.
func (k *KpCommands) paletteCommand() palette.PaletteCommand {
	sub := []palette.PaletteCommand{
		{
			ID:          "kp-doctor",
			Verb:        "check environment",
			Description: "Python deps, node, local OCR CLI and course folders",
			Run:         func() { k.Run([]string{"doctor"}) },
		},
		{
			ID:          "kp-mapping",
			Verb:        "build mapping table",
			Description: "knowledge point ↔ material ↔ page (no descriptions needed)",
			Run:         func() { k.Run([]string{"mapping"}) },
		},
		{
			ID:          "kp-chapter",
			Verb:        "run one chapter…",
			Description: "fills /kp chapter — add the chapter number and press Enter",
			Run: func() {
				if k.composer != nil {
					k.composer.AppendInput("/kp chapter ")
				}
			},
		},
		{
			ID:          "kp-all",
			Verb:        "run all chapters",
			Description: "mapping table plus every registered chapter",
			Run:         func() { k.Run([]string{"all"}) },
		},
	}
	return palette.PaletteCommand{
		ID:           "kp-pipeline",
		Noun:         "kp-pipeline",
		Verb:         "kp-pipeline",
		Description:  "Course material → knowledge-point mapping table and chapter descriptions",
		Keywords:     []string{"kp", "knowledge", "course", "mapping", "知识点", "课件", "教材"},
		SubmenuTitle: "kp-pipeline",
		Submenu:      sub,
	}
}

// kpJobLabel names a job for the toast.
func kpJobLabel(job string) string {
	switch {
	case job == "":
		return "starting (doctor → mapping → chapters)"
	case strings.HasPrefix(job, "chapter"):
		return job
	default:
		return job
	}
}

// buildKpPrompt returns the prompt for one kp-pipeline job. The skill itself
// carries the procedure; the prompt pins the job and the non-negotiables so a
// turn that only skims the catalog still lands on the same rails.
func buildKpPrompt(job string) string {
	var b strings.Builder
	b.WriteString("用 kp-pipeline skill 处理本课程的资料（课件 PPTX / 教材 PDF + 知识点清单）。\n\n")
	b.WriteString("先读 `skills://kp-pipeline/SKILL.md`（需要细节时再读同目录的 " +
		"`scripts/README.md` 与 `scripts/CHAPTER_BRIEF.md`），然后在其 scripts 目录下执行：\n" +
		"`cd ~/.phi/skills/kp-pipeline/scripts`\n\n")
	switch {
	case job == "":
		b.WriteString("先跑 `python run.py doctor` 看环境，缺项就按输出提示补齐并告诉我；\n" +
			"材料齐全后按 skill 里的流程推进：先出知识点—材料—页码映射表（`python run.py mapping`），" +
			"再按章出结构化描述（每章用 `python run.py chapter N`，描述交给子 agent 填内容）。\n")
	case job == "doctor":
		b.WriteString("跑 `python run.py doctor`，把输出里的每一项（Python 依赖 / node / 本地 OCR CLI / 课件目录）" +
			"报给我，缺什么就给出具体补法（缺哪个包、环境变量该设成什么）。\n")
	case job == "mapping":
		b.WriteString("跑映射链：`python run.py mapping`，然后在 `mapping.py` 里补齐本课程的知识点 ↔ 材料 ↔ 页码记录" +
			"（页码按 `slide_outline.py` 的逐页大纲判断），再出表并 `python verify_outputs.py --mapping` 校验。\n")
	case job == "all":
		b.WriteString("跑 `python run.py all`：映射表 + 所有已登记章节的描述，最后逐条核对校验输出。\n")
	case strings.HasPrefix(job, "chapter"):
		b.WriteString("跑 `python run.py " + job + "`。若该章还没建骨架，先 `python new_chapter.py` 生成并登记；" +
			"描述内容按 `CHAPTER_BRIEF.md` 交给子 agent（`agent_spawn(role='worker')`）填写，" +
			"回来后再跑一遍直到「复核结果: 通过」。\n")
	default:
		b.WriteString("按我给的参数执行：`python run.py " + job + "`。\n")
	}
	b.WriteString("\n做完把产出文件路径（`知识点-PPT页码对应表.md` / `第N章_知识点结构化描述.md`）和校验结果列出来；" +
		"有拿不准的页码或图归属，单独列一节问我，不要自己改 `mapping.py` 里的既成记录。")
	return b.String()
}

func (k *KpCommands) toast(msg string, kind toast.ToastKind) {
	publishToast(k.Bus, msg, kind, 3*time.Second)
}
