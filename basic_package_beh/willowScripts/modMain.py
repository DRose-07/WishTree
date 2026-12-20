# -*- coding: utf-8 -*-
from mod.common.mod import Mod
import mod.server.extraServerApi as api


@Mod.Binding(name="WishTree", version="0.1")
class WishTree(object):
    @Mod.InitServer()
    def initServer(self):
        api.RegisterSystem("WishTree", "WillowServer", "willowScripts.server.modServer.ServerHandler")

    @Mod.DestroyServer()
    def destroyServer(self):
        pass

    @Mod.InitClient()
    def initClient(self):
        pass

    @Mod.DestroyClient()
    def destroyClient(self):
        pass
