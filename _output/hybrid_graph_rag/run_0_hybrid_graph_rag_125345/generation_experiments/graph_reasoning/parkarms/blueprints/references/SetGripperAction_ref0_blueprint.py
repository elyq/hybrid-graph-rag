# Node: SetGripperAction
# ID: SetGripperAction_d78b36ce
# Complexity Score: 33
# Reference Index: 0
# Source: sibling

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        gripper: str
        """
        The gripper that should be set
        """
        motion: str
        """
        The motion that should be set on the gripper
        """

            @with_tree
        def perform(self) -> None:
            MoveGripperMotion(
                gripper=self.gripper, motion=self.motion
            ).resolve().perform()

            def to_sql(self) -> Base:
            return ORMSetGripperAction(self.gripper, self.motion)

            def insert(
            self, session: sqlalchemy.orm.session.Session, *args, **kwargs
        ) -> Base:
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action