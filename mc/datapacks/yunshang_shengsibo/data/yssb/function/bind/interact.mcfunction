# 玩家右键访客驿站「账号绑定台」或「寻宠台」
advancement revoke @s only yssb:interact/desk
execute as @s at @s at @e[tag=yssb_desk,limit=1,sort=nearest,distance=..6] run function yssb:bind/desk_dispatch
