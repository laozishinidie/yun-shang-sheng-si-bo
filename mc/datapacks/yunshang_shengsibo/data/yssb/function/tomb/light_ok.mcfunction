# 点灯成功：计个人点数、消耗一盏手持灯具、播放点火声与提示
scoreboard players add @s yssb_lamps 1
execute unless entity @s[gamemode=creative] unless entity @s[gamemode=spectator] run clear @s #yssb:memorial_lamps 1
playsound minecraft:item.flintandsteel.use player @a[distance=..16] ~ ~1.2 ~ 0.8 1.1
execute unless score @s yssb_lang matches 1 run tellraw @s [{"text":"[云上墓园] ","color":"gold"},{"text":"你为 ","color":"#e2e8f0"},{"nbt":"CustomName","entity":"@e[tag=yssb_tomb_interact,limit=1,sort=nearest,distance=..4]","interpret":true},{"text":" 点亮了一盏长明烛（累计点灯 ","color":"#e2e8f0"},{"score":{"name":"*","objective":"yssb_lamps"},"color":"gold"},{"text":" 次）。","color":"#e2e8f0"}]
execute if score @s yssb_lang matches 1 run tellraw @s [{"text":"[Graveyard] ","color":"gold"},{"text":"You lit a memorial candle for ","color":"#e2e8f0"},{"nbt":"CustomName","entity":"@e[tag=yssb_tomb_interact,limit=1,sort=nearest,distance=..4]","interpret":true},{"text":" (lit ","color":"#e2e8f0"},{"score":{"name":"*","objective":"yssb_lamps"},"color":"gold"},{"text":").","color":"#e2e8f0"}]
