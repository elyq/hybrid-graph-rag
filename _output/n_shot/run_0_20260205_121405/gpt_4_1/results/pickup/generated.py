#! pylint: skip-file
# type: ignore

class PickUpAction(ActionDesignatorDescription):
    """
    Picks up an object using a specified arm and grasp.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object to be picked up.
        """
        arm: str
        """
        Arm that should be used for picking up the object.
        """
        grasp: str
        """
        Grasp type to be used for picking up the object.
        """

        @with_tree
        def perform(self) -> None:
            PickUpMotion(
                object_designator=self.object_designator,
                arm=self.arm,
                grasp=self.grasp,
            ).resolve().perform()

        def to_sql(self) -> ORMPickUpAction:
            return ORMPickUpAction(self.arm, self.grasp)

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            action = super().insert(session)
            if self.object_designator:
                od = self.object_designator.insert(session)
                action.object = od.id
            else:
                action.object = None
            session.add(action)
            session.commit()
            return action

    def __init__(
        self,
        object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ],
        arms: List[str],
        grasps: List[str],
        resolver=None,
    ):
        """
        Create an Action Description to pick up an object.

        :param object_designator_description: Description of object to pick up.
        :param arms: List of possible arms to use.
        :param grasps: List of possible grasps to use.
        :param resolver: Grounding method to resolve this designator.
        """
        super(PickUpAction, self).__init__(resolver)
        self.object_designator_description: Union[
            ObjectDesignatorDescription, ObjectDesignatorDescription.Object
        ] = object_designator_description
        self.arms: List[str] = arms
        self.grasps: List[str] = grasps

    def ground(self) -> Action:
        """
        Default resolver that returns a performable designator with the first entries from the list of possible entries.

        :return: A performable designator
        """
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )
        return self.Action(obj_desig, self.arms[0], self.grasps[0])