# pylint: skip-file
# type: ignore

# Generated: ParkArmsAction
# Exemplar: All
# Valid: True

class ParkArmsAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        arms: list[str]
        """
        List of arms that should be parked
        """
        park_position: str = ""
        """
        The position to which the arms should be parked
        """
        @with_tree
        def perform(self) -> None:
            ParkArmsMotion(arms=self.arms).resolve().perform()
        def to_sql(self):
            return ORMParkArmsAction(self.arms)
        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, arms: List[str], resolver=None):
        super(ParkArmsAction, self).__init__(resolver)
        self.arms: List[str] = arms

    def ground(self) -> Action:
        return self.Action(self.arms)

    def __iter__(self):
        yield self.ground()