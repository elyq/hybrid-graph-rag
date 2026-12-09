# Node: BulletWorld.exit
# ID: BulletWorld.exit_38227ee9
# Score: 0.8406049994747158
# Source: framework

    def exit(self) -> None:
        # True if this is NOT the shadow world since it has a reference to the
        # Shadow world
        time.sleep(0.1)
        if self.shadow_world:
            self.world_sync.terminate = True
            self.world_sync.join()
            self.shadow_world.exit()
        p.disconnect(self.client_id)
        if self._gui_thread:
            self._gui_thread.join()
        if BulletWorld.current_bullet_world == self:
            BulletWorld.current_bullet_world = None
        BulletWorld.robot = None