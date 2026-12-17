# 右键晨报牌：输出当前同步数据的详细晨报
advancement revoke @s only yssb:interact/report
function yssb:generated/morning_report
playsound minecraft:block.amethyst_block.chime player @s ~ ~ ~ 0.7 1.1
