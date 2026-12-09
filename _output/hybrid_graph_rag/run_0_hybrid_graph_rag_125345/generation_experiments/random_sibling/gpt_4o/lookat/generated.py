# pylint: skip-file
# type: ignore

# Generated: LookAtAction
# Exemplar: MoveTorsoAction
# Valid: True

class LookAtAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target: tuple
        """
        Target point in 3D space to look at
        """
        
        @with_tree
        def perform(self) -> None:
            LookAtMotion(
                [robot_description.head_joint], [self.target]
            ).resolve().perform()

        def to_sql(self):
            return ORMLookAtAction(self.target)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            look_at_action = super().insert(session)
            session.add(look_at_action)
            session.commit()
            return look_at_action

    def __init__(self, target: List[float], resolver=None):
        super().__init__(resolver)
        self.target: List[float] = target

    def ground(self) -> Action:
        return self.Action(self.target)

    def __iter__(self):
        ...