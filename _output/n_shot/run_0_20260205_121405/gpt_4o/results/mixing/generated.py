#! pylint: skip-file
# type: ignore

class MixingAction(ActionDesignatorDescription):
    """
    Designator to let the robot perform a mixing action.
    """

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        """
        Action class for the Mixing action.
        """

        object_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the object that should be mixed.
        """

        arm: str
        """
        The arm that should be used for mixing.
        """

        tool: str
        """
        The tool to mix with.
        """

        technique: str
        """
        Technique used to mix the object.
        """

        object_at_execution: Optional[ObjectDesignatorDescription.Object] = (
            dataclasses.field(init=False, repr=False)
        )
        """
        The object at the time this Action got created. It is used to be a static, information holding entity. It is
        not updated when the BulletWorld object is changed.
        """

        @with_tree
        def perform(self) -> None:
            """
            Perform the mixing action using the specified object, arm, tool, and technique.
            """
            # Store the object's data copy at execution
            self.object_at_execution = self.object_designator.data_copy()

            # Retrieve object and robot from designators
            object = self.object_designator.bullet_world_object

            # Get the pose of the object
            object_pose = object.get_pose()

            # Perform the mixing motion
            MixingMotion(
                object_pose=object_pose,
                arm=self.arm,
                tool=self.tool,
                technique=self.technique
            ).resolve().perform()

        def to_sql(self) -> Base:
            """
            Convert the action to a corresponding SQL representation for storage.
            """
            raise NotImplementedError()

        def insert(self, session: sqlalchemy.orm.session.Session, **kwargs):
            """
            Insert the mixing action into the database session.
            """
            raise NotImplementedError()

    def __init__(
        self,
        object_designator_description: ObjectDesignatorDescription,
        arms: List[str],
        resolver=None,
    ):
        """
        Initialize the MixingAction with object designators and arms.

        :param object_designator_description: Object designator for the object to be mixed.
        :param arms: List of possible arms that could be used.
        :param resolver: An optional resolver for dynamic parameter selection.
        """
        super(MixingAction, self).__init__(resolver)
        self.object_designator_description: ObjectDesignatorDescription = (
            object_designator_description
        )
        self.arms: List[str] = arms

    def ground(self) -> Action:
        """
        Default resolver, returns a performable designator with the first entries from the lists of possible parameter.

        :return: A performable designator
        """
        return self.Action(
            self.object_designator_description.resolve(),
            self.arms[0],
            tool="spoon",
            technique="stirring"
        )