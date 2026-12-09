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

        container_designator: ObjectDesignatorDescription.Object
        """
        Object designator describing the container in which to mix.
        """

        tool: str
        """
        The tool to use for mixing (e.g., 'spoon', 'whisk').
        """

        arm: str
        """
        The arm that should be used for mixing.
        """

        technique: str
        """
        The mixing technique to use (e.g., 'stir', 'whisk').
        """

        duration: float
        """
        Duration of the mixing action in seconds.
        """

        container_at_execution: Optional[ObjectDesignatorDescription.Object] = (
            dataclasses.field(init=False, repr=False)
        )
        """
        The container at the time this Action got created. Used as a static, information holding entity.
        """

        @with_tree
        def perform(self) -> None:
            """
            Perform the mixing action using the specified container, tool, arm, technique, and duration.
            """
            # Store the container's data copy at execution
            self.container_at_execution = self.container_designator.data_copy()

            # Retrieve the container object
            container = self.container_designator.bullet_world_object

            # Get the pose of the container
            container_pose = container.get_pose()

            # Optionally, adjust the pose for mixing (e.g., above the container)
            mixing_pose = container_pose.copy()
            mixing_pose.pose.position.z += 0.1  # Raise above the container

            # Move the tool to the mixing pose
            MoveTCPMotion(mixing_pose, self.arm).resolve().perform()

            # Perform the mixing motion
            MixingMotion(
                container=self.container_designator,
                tool=self.tool,
                arm=self.arm,
                technique=self.technique,
                duration=self.duration,
            ).resolve().perform()

        def to_sql(self) -> Base:
            raise NotImplementedError()

        def insert(
            self, session: sqlalchemy.orm.session.Session, *args, **kwargs
        ) -> Base:
            raise NotImplementedError()

    def __init__(
        self,
        container_designator_description: ObjectDesignatorDescription,
        tools: List[str],
        arms: List[str],
        techniques: List[str],
        durations: List[float],
        resolver=None,
    ):
        """
        Initialize the MixingAction with container designators, tools, arms, techniques, and durations.

        :param container_designator_description: Object designator for the container to mix in.
        :param tools: List of possible tools to use for mixing.
        :param arms: List of possible arms that could be used.
        :param techniques: List of possible mixing techniques.
        :param durations: List of possible durations for the mixing action.
        :param resolver: An optional resolver for dynamic parameter selection.
        """
        super(MixingAction, self).__init__(resolver)
        self.container_designator_description: ObjectDesignatorDescription = container_designator_description
        self.tools: List[str] = tools
        self.arms: List[str] = arms
        self.techniques: List[str] = techniques
        self.durations: List[float] = durations

    def __iter__(self):
        for container, tool, arm, technique, duration in itertools.product(
            iter(self.container_designator_description),
            self.tools,
            self.arms,
            self.techniques,
            self.durations,
        ):
            yield self.Action(
                container,
                tool,
                arm,
                technique,
                duration,
            )

    def ground(self) -> Action:
        """
        Default resolver, returns a performable designator with the first entries from the lists of possible parameters.

        :return: A performable designator
        """
        return next(iter(self))