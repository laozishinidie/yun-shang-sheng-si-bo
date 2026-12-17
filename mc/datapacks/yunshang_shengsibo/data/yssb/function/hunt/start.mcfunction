# 寻宝台：开始（或重开）一轮找宠物寻宝
advancement revoke @s only yssb:interact/hunt
playsound minecraft:block.note_block.bell master @a[distance=..24] ~ ~ ~ 0.7 1.1
function yssb:generated/hunt_roll
