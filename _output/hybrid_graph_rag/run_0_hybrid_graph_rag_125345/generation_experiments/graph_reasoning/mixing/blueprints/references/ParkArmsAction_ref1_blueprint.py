# Node: ParkArmsAction
# ID: ParkArmsAction_d78b36ce
# Complexity Score: 49
# Reference Index: 1
# Source: sibling

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        arm: Arms
        """
        Entry from the enum for which arm should be parked
        """

            @with_tree
        def perform(self) -> None:
            # Create the keyword arguments
            kwargs = {}

            # Add park left arm if wanted
            if self.arm in [Arms.LEFT, Arms.BOTH]:
                kwargs["left_arm_config"] = "park"

            # Add park right arm if wanted
            if self.arm in [Arms.RIGHT, Arms.BOTH]:
                kwargs["right_arm_config"] = "park"

            MoveArmJointsMotion(**kwargs).resolve().perform()

            def to_sql(self) -> ORMParkArmsAction:
            return ORMParkArmsAction(self.arm.name)

            def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action