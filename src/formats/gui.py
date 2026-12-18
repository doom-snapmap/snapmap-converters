MATERIAL_TEMPLATE = """{
stageprogram	"guiblend"
transmap	"%s"
lightprojatlasscalebias	0.000000
lightfalloffatlasscalebias	0.000000
decalsatlasalbedoscalebias	0.000000
decalsatlasspecularscalebias	0.000000
decalsatlasnormalscalebias	0.000000
virtualtexturefeedbackfloat	{ 1.000000, 2048.000000, 245760.000000, 16.000000 }
physicalfilterparms	physicalvmtrfilterparms
minlodmap	_black
pagetablemap	_vmtrpagetable
physicalmappingsmap	_physicalvmtrmappings
physicalpagesmaparray0	_physicalvmtrpages0
physicalpagesmaparray1	_physicalvmtrpages0
physicalpagesmap4	_black
physicalpagesprtmap4	_black
}
"""


def material_decl(transmap: str) -> str:
    return MATERIAL_TEMPLATE % transmap
