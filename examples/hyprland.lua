local mirza = 'mirza'
hl.bind("SUPER + SHIFT + D", hl.dsp.exec_cmd(mirza), { release = true })
hl.bind("SUPER + SHIFT + CTRL + D", hl.dsp.exec_cmd(mirza .. " --fa"), { release = true })
hl.bind("SUPER + CTRL + D", hl.dsp.exec_cmd(mirza .. " --en"), { release = true })
hl.bind("SUPER + ALT + D", hl.dsp.exec_cmd(mirza .. " --cancel"), { release = true })
