# Ground Truth: DetectAction
# Source: inputs/action_designators

#! pylint: skip-file
# type: ignore


class DetectAction(ActionDesignatorDescription):
    """
    Detects an object that fits the object description and returns an object designator describing the object.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator loosely describing the object, e.g. only type.
        """

        @with_tree
        def perform(self) -> Any:
            return (
                DetectingMotion(object_type=self.object_designator.type)
                .resolve()
                .perform()
            )

        def to_sql(self) -> Base:
            raise NotImplementedError()

        def insert(
            self, session: sqlalchemy.orm.session.Session, *args, **kwargs
        ) -> Base:
            raise NotImplementedError()

    def __init__(
        self, object_designator_description: ObjectDesignatorDescription, resolver=None
    ):
        """
        Tries to detect an object in the field of view (FOV) of the robot.

        :param object_designator_description: Object designator describing the object
        :param resolver: An alternative resolver
        """
        super(DetectAction, self).__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription = (
            object_designator_description
        )

    def ground(self) -> Action:
        """
        Default resolver that returns a performable designator with the resolved object description.

        :return: A performable designator
        """
        return self.Action(self.object_designator_description.resolve())
