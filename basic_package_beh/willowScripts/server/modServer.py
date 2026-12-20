# -*- coding: utf-8 -*-
import math
import random
import time
import mod.server.extraServerApi as api

factory = api.GetEngineCompFactory()
level = api.GetLevelId()
ITEM = "wishtree:willow"
WISHES = (
    ("rain", "钻石雨", (u"钻石",)),
    ("house", "林间木屋", (u"房子", u"盖房", u"建房", u"木屋", u"小屋")),
    ("beam", "穿山炮", (u"打穿", u"穿山", u"开炮", u"一炮", u"轰穿")),
)
TERRAIN = set("minecraft:" + name for name in (
    "stone dirt grass grass_block gravel sand sandstone red_sandstone "
    "deepslate tuff granite andesite diorite clay snow snow_layer "
    "netherrack basalt end_stone calcite coal_ore iron_ore copper_ore "
    "deepslate_coal_ore deepslate_iron_ore deepslate_copper_ore"
).split())


def grid(pos):
    return tuple(int(math.floor(v)) for v in pos)


def cabin(pos, direction):
    x, y, z = grid(pos)
    dx, _, dz = direction
    if abs(dx) > abs(dz):
        dx, dz = (1 if dx > 0 else -1), 0
    else:
        dx, dz = 0, (1 if dz > 0 else -1)
    for depth in range(2, 7):
        for side in range(-2, 3):
            for h in range(-1, 4):
                name = None
                if h == -1:
                    name = "planks"
                elif h == 3:
                    name = "glowstone" if side == 0 and depth == 4 else "planks"
                elif abs(side) == 2 and depth in (2, 6):
                    name = "log"
                elif depth == 2 and side == 0 and h < 2:
                    pass  # 留出两格高的门洞
                elif abs(side) == 2 or depth in (2, 6):
                    name = "glass" if h == 1 and (depth == 4 or side == 0) else "planks"
                yield (x + dx*depth + dz*side, y+h, z + dz*depth - dx*side), name


def tunnel(pos, direction):
    # 沿主轴逐层取截面，斜射时保持相邻截面连通。
    axis = max(range(3), key=lambda i: abs(direction[i]))
    a, b = (axis+1) % 3, (axis+2) % 3
    for step in range(2, int(40 * abs(direction[axis])) + 1):
        distance = step / abs(direction[axis])
        center = grid([pos[i] + distance*direction[i] + (1.5 if i == 1 else 0)
                       for i in range(3)])
        for u in (-1, 0, 1):
            for v in (-1, 0, 1):
                point = list(center)
                point[a] += u
                point[b] += v
                yield tuple(point)


class ServerHandler(api.GetServerSystemCls()):
    def __init__(self, namespace, systemName):
        super(ServerHandler, self).__init__(namespace, systemName)
        self.pending = {}
        self.last = {}
        self.events = (("ServerChatEvent", self.chat),
                       ("ServerItemTryUseEvent", self.use),
                       ("ServerItemUseOnEvent", self.use),
                       ("DelServerPlayerEvent", self.leave))
        for event, callback in self.events:
            self.ListenForEvent(api.GetEngineNamespace(), api.GetEngineSystemName(),
                                event, self, callback)

    def Destroy(self):
        for event, callback in self.events:
            self.UnListenForEvent(api.GetEngineNamespace(), api.GetEngineSystemName(),
                                  event, self, callback)

    def leave(self, args):
        pid = args.get("id") or args.get("playerId")
        self.pending.pop(pid, None)
        self.last.pop(pid, None)

    def tell(self, pid, text):
        factory.CreateMsg(level).NotifyOneMessage(pid, "§a[许愿柳] §f" + text)

    def chat(self, args):
        pid = args.get("playerId")
        msg = args.get("message") or ""
        if isinstance(msg, bytes):
            msg = msg.decode("utf-8", "ignore")
        if not pid or msg.startswith("/") or args.get("cancel"):
            return
        if msg.strip() == u"取消许愿":
            self.pending.pop(pid, None)
            self.tell(pid, "已取消许愿。")
            return
        matches = [(key, title) for key, title, words in WISHES if any(w in msg for w in words)]
        if len(matches) > 1:
            self.pending.pop(pid, None)
            self.tell(pid, "一次只能许一个愿，请重新输入。")
        elif matches:
            key, title = matches[0]
            self.pending[pid] = key
            self.tell(pid, "已记下「%s」，使用许愿柳即可实现。" % title)

    def use(self, args):
        pid = args.get("playerId") or args.get("entityId")
        # ServerItemUseOnEvent also reports the item name directly on the event.
        item = args.get("itemDict") or args.get("item") or {}
        name = args.get("itemName") or item.get("newItemName") or item.get("itemName")
        if not pid or name != ITEM:
            return
        now = time.time()
        if now - self.last.get(pid, 0) < 0.6:
            return
        self.last[pid] = now
        key = self.pending.get(pid)
        if not key:
            self.tell(pid, "先在聊天框说「我要钻石」「打穿地形」或「建个房子」。")
            return
        pos = factory.CreatePos(pid).GetFootPos()
        rot = factory.CreateRot(pid).GetRot()
        dim = factory.CreateDimension(pid).GetEntityDimensionId()
        if pos is None or rot is None or dim is None:
            return
        direction = api.GetDirFromRot(rot)
        ok, text = getattr(self, key)(pos, direction, dim)
        if ok:
            self.pending.pop(pid, None)
        self.tell(pid, text)

    def rain(self, pos, direction, dim):
        x, y, z = pos
        blocks = factory.CreateBlockInfo(level)
        count = 0
        for i in range(24):
            point = (x+random.uniform(-3, 3), y+random.uniform(7, 15), z+random.uniform(-3, 3))
            if (blocks.GetBlockNew(grid(point), dim) or {}).get("name") != "minecraft:air":
                continue
            entity = self.CreateEngineItemEntity(
                {"newItemName": "minecraft:diamond", "count": 1, "newAuxValue": 0}, dim, point)
            if entity and entity != "-1":
                count += 1
        if count:
            return True, "抬头看！%d 颗钻石从天而降。" % count
        return False, "上方没有空间，请到空旷处重试。"

    def beam(self, pos, direction, dim):
        blocks = factory.CreateBlockInfo(level)
        count = 0
        for point in tunnel(pos, direction):
            name = (blocks.GetBlockNew(point, dim) or {}).get("name")
            if name in TERRAIN and blocks.SetBlockNew(point, {"name": "minecraft:air", "aux": 0}, 0, dim):
                count += 1
        if count:
            return True, "轰！穿山炮击碎了 %d 格地形。" % count
        return False, "没有击中可破坏的地形，瞄准山体再试。"

    def house(self, pos, direction, dim):
        blocks = factory.CreateBlockInfo(level)
        floor = grid(pos)[1] - 1
        plan = []
        for point, name in cabin(pos, direction):
            old = blocks.GetBlockNew(point, dim) or {}
            allowed = ("minecraft:grass", "minecraft:grass_block", "minecraft:dirt",
                       "minecraft:stone", "minecraft:sand") if point[1] == floor else (
                           "minecraft:air", "minecraft:tallgrass", "minecraft:short_grass")
            if old.get("name") not in allowed:
                return False, "前方需要 5×5 的平地和四格净空，换个位置再试。"
            if name or old["name"] != "minecraft:air":
                plan.append((point, {"name": "minecraft:" + (name or "air"), "aux": 0}, old))
        placed = []
        for point, block, old in plan:
            if not blocks.SetBlockNew(point, block, 0, dim):
                for location, original in reversed(placed):
                    blocks.SetBlockNew(location, original, 0, dim)
                return False, "这里无法建造，请换个位置。"
            placed.append((point, old))
        return True, "木屋建好了，门口就在你面前。"
