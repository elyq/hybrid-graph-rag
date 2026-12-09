# pylint: skip-file
# type: ignore

# Generated: LookAtAction
# Exemplar: All
# Valid: True

class LookAtAction(ActionDesignatorDescription):
    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        target: ObjectDesignatorDescription.Object
        """
        Object designator describing the target that should be looked at.
        """
        head: float
        """
        Head position for looking at the target.
        """
        
        @with_tree
        def perform(self) -> None:
            LookAtMotion(
                target=self.target, head=self.head
            ).resolve().perform()

        def to_sql(self):
            return ORMLookAtAction(self.target)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            session.add(action)
            session.commit()
            return action

    def __init__(self, target: Union[Pose, ObjectDesignatorDescription], resolver=None):
        super(LookAtAction, self).__init__(resolver)
        self.target: Union[Pose, ObjectDesignatorDescription] = target

    def ground(self) -> Action:
        return self.Action(self.target[0], self.head[0])

    def __iter__(self):
        ...