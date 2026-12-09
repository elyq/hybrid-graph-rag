# Node: CloseAction
# ID: CloseAction_d78b36ce
# Complexity Score: 35
# Reference Index: 0
# Source: sibling

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectPart.Object
        """
        Object designator describing the object that should be closed
        """
        arm: str
        """
        Arm that should be used for closing
        """

            def perform(self) -> Any:
            MoveTCPMotion(
                self.object_designator.part_pose, self.arm
            ).resolve().perform()
            ClosingMotion(self.object_designator, self.arm).resolve().perform()

            def to_sql(self) -> Base:
            raise NotImplementedError()

            def insert(
            self, session: sqlalchemy.orm.session.Session, *args, **kwargs
        ) -> Base:
            raise NotImplementedError()