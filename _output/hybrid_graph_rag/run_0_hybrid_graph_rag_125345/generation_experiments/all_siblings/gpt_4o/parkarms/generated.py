# pylint: skip-file
# type: ignore

# Generated: ParkArmsAction
# Exemplar: All
# Valid: True

class ParkArmsAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        arm: str
        """
        The arm that should be parked
        """
        position: str
        """
        The position to which the arm should be parked
        """
        
        @with_tree
        def perform(self) -> None:
            ParkArmsMotion(arms=self.arm).resolve().perform()

        def to_sql(self) -> ORMParkArmsAction:
            return ORMParkArmsAction(self.arm)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, arms: List[str], resolver=None):
        super(ParkArmsAction, self).__init__(resolver)
        self.arms: List[str] = arms

    def ground(self) -> Action:
        return self.Action(self.arms[0], self.positions[0])

    def __iter__(self):
        ...