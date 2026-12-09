# Node: MoveTorsoAction
# ID: MoveTorsoAction_d78b36ce
# Complexity Score: 30
# Reference Index: 0
# Source: sibling

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):

        position: float
        """
        Target position of the torso joint
        """

            @with_tree
        def perform(self) -> None:
            MoveJointsMotion(
                [robot_description.torso_joint], [self.position]
            ).resolve().perform()

            def to_sql(self):
            return ORMMoveTorsoAction(self.position)

            def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action