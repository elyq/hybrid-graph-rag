# Node: LookAtAction
# ID: LookAtAction_d78b36ce
# Complexity Score: 26
# Reference Index: 0
# Source: sibling

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target: Pose
        """
        Position at which the robot should look, given as 6D pose
        """

            @with_tree
        def perform(self) -> None:
            LookingMotion(target=self.target).resolve().perform()

            def to_sql(self) -> Base:
            raise NotImplementedError()

            def insert(
            self, session: sqlalchemy.orm.session.Session, *args, **kwargs
        ) -> Base:
            raise NotImplementedError()