# 昼夜背景音乐：白天唱片 cat，夜里唱片 mellohi（原版唱片音效，无版权问题）。
# 只发给未静音玩家（yssb_music 非 1），音量 0.5，在玩家位置播放，切换自然不刺耳。
execute if score #daytime yssb_timer matches 0..11999 as @a unless score @s yssb_music matches 1 at @s run playsound minecraft:music_disc.cat music @s ~ ~ ~ 0.5 1
execute if score #daytime yssb_timer matches 12000..23999 as @a unless score @s yssb_music matches 1 at @s run playsound minecraft:music_disc.mellohi music @s ~ ~ ~ 0.5 1
