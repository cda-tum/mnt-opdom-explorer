"""Settings panel view for the Operational Domain Explorer."""

from __future__ import annotations

from contextlib import ExitStack
from functools import partial
from typing import TYPE_CHECKING, Literal

from PyQt6.QtCore import QSignalBlocker, pyqtSlot
from PyQt6.QtGui import QStandardItemModel, QValidator
from PyQt6.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..models import (
    ApplicationSettingsModel,
    AxisScale,
    BooleanFunction,
    InputSignalEncoding,
    OperationalCondition,
    OperationalDomainAlgorithm,
    OperationalDomainSettingsModel,
    SimulationEngine,
    SweepDimension,
    SweepDimensionModel,
)
from ..models.settings_constants import (
    MAX_EPSILON_R,
    MAX_LAMBDA_TF,
    MAX_MU_MINUS,
    MAX_RANDOM_SAMPLES,
    MIN_EPSILON_R,
    MIN_LAMBDA_TF,
    MIN_MU_MINUS,
    MIN_RANDOM_SAMPLES,
)
from ..utils import IconLoader
from ..utils.theme import get_theme_colors
from .constants import (
    BUTTON_BORDER_RADIUS,
    BUTTON_DISABLED_DARKER,
    BUTTON_HOVER_LIGHTER,
    BUTTON_PADDING_HORIZONTAL,
    BUTTON_PADDING_VERTICAL,
    BUTTON_PRESSED_DARKER,
    EPSILON_R_DECIMALS,
    EPSILON_R_STEP,
    FONT_SIZE_BUTTON,
    INFO_TAG_STRETCH,
    LABEL_STRETCH,
    LAMBDA_TF_DECIMALS,
    LAMBDA_TF_STEP,
    MU_MINUS_DECIMALS,
    MU_MINUS_STEP,
    RADIO_BUTTON_STRETCH,
    RANDOM_SAMPLES_STEP,
    RUN_BUTTON_MIN_HEIGHT,
    SETTINGS_FORM_SPACING,
    SETTINGS_INNER_MARGIN,
    SETTINGS_OUTER_MARGIN,
    SETTINGS_SECTION_SPACING,
    SWEEP_DIM_COMBO_STRETCH,
    SWEEP_DIM_LABEL_STRETCH,
    SWEEP_DIM_LOG_CHECKBOX_STRETCH,
    SWEEP_DIM_SPACING,
    WIDGET_STRETCH,
)
from .theme import (
    BUTTON_BG_COLOR,
    BUTTON_TEXT_COLOR,
)
from .widgets import IconGroupBoxWidget, InfoTagWidget, RangeSelectorWidget, SectionHeaderWidget

if TYPE_CHECKING:
    from ..viewmodels import SettingsViewModel


class _SeedValidator(QValidator):
    """Allow an empty seed or an unsigned 64-bit integer, including zero."""

    def validate(self, text: str | None, pos: int) -> tuple[QValidator.State, str, int]:
        """Accept only seeds that can be passed to the native sampler."""
        text = text or ""
        valid = not text or (len(text) <= 20 and text.isascii() and text.isdecimal() and int(text) < 2**64)
        return (self.State.Acceptable if valid else self.State.Invalid), text, pos


class Settings(QWidget):
    """Panel for application and simulation settings.

    Connects UI elements to a SettingsViewModel and updates the display based on ViewModel signals.
    """

    def __init__(self, view_model: SettingsViewModel, parent: QWidget | None = None) -> None:
        """Initializes the Settings panel.

        Args:
            view_model: The SettingsViewModel instance.
            parent: The parent widget, if any.
        """
        super().__init__(parent)  # ty: ignore[invalid-argument-type] (PyQt6 incorrectly types parent as Self)
        self._vm = view_model
        self._icon_loader = IconLoader()
        self._x_param_combo: QComboBox
        self._y_param_combo: QComboBox
        self._z_param_combo: QComboBox
        self._x_range_selector_widget: RangeSelectorWidget
        self._y_range_selector_widget: RangeSelectorWidget
        self._z_range_selector_widget: RangeSelectorWidget
        self._signal_blocked_widgets: tuple[QWidget, ...] = ()

        self._init_ui()
        self._connect_ui_to_vm()
        self._vm.settings_changed.connect(self.populate_settings)
        self._apply_styles()
        self.populate_settings(self._vm.current_settings)

    def _init_ui(self) -> None:
        """Sets up the main UI structure of the settings panel."""
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(
            SETTINGS_OUTER_MARGIN, SETTINGS_OUTER_MARGIN, SETTINGS_OUTER_MARGIN, SETTINGS_OUTER_MARGIN
        )

        # --- Header ---
        header_widget = SectionHeaderWidget(self._icon_loader.load_icon("cog"), "Settings")
        outer_layout.addWidget(header_widget)

        # --- Scroll Area ---
        scroll_area = QScrollArea(self)
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)

        self.scroll_content_widget = QWidget()
        main_layout = QVBoxLayout(self.scroll_content_widget)
        main_layout.setContentsMargins(
            SETTINGS_INNER_MARGIN, SETTINGS_INNER_MARGIN, SETTINGS_INNER_MARGIN, SETTINGS_INNER_MARGIN
        )
        main_layout.setSpacing(SETTINGS_SECTION_SPACING)

        main_layout.addWidget(self._create_physical_simulation_group())
        main_layout.addWidget(self._create_gate_function_group())
        main_layout.addWidget(self._create_operational_domain_group())
        main_layout.addStretch(1)

        self.scroll_content_widget.setLayout(main_layout)
        scroll_area.setWidget(self.scroll_content_widget)
        outer_layout.addWidget(scroll_area)

        self.run_button = QPushButton("Run Operational Domain Simulation")
        self.run_button.setObjectName("runButton")
        self.run_button.setIcon(self._icon_loader.load_icon("play"))
        self.run_button.setMinimumHeight(RUN_BUTTON_MIN_HEIGHT)
        self.run_button.clicked.connect(self._vm.request_run_simulation)
        outer_layout.addWidget(self.run_button)

        self.setLayout(outer_layout)
        self._initialize_signal_blocked_widgets()

    def _create_physical_simulation_group(self) -> IconGroupBoxWidget:
        """Creates the group box for physical simulation settings.

        Returns:
            IconGroupBoxWidget: The group box containing all physical simulation settings.
        """
        group_box = IconGroupBoxWidget("Physical Simulation", self._icon_loader.load_icon("atom"))
        layout = QFormLayout()
        layout.setSpacing(SETTINGS_FORM_SPACING)

        self.engine_combo = QComboBox()
        for e in SimulationEngine:
            self.engine_combo.addItem(e.value)
        engine_info = InfoTagWidget("Select the simulation engine to use.")
        engine_row = QHBoxLayout()
        engine_label = QLabel("Simulation Engine:")
        engine_row.addWidget(engine_label, LABEL_STRETCH)
        engine_row.addWidget(self.engine_combo, WIDGET_STRETCH)
        engine_row.addWidget(engine_info, INFO_TAG_STRETCH)
        layout.addRow(engine_row)

        self.epsilon_r_spinbox = QDoubleSpinBox()
        self.epsilon_r_spinbox.setRange(MIN_EPSILON_R, MAX_EPSILON_R)
        self.epsilon_r_spinbox.setDecimals(EPSILON_R_DECIMALS)
        self.epsilon_r_spinbox.setSingleStep(EPSILON_R_STEP)
        epsilon_info = InfoTagWidget("epsilon_r is the dielectric constant.")
        epsilon_row = QHBoxLayout()
        epsilon_label = QLabel("εᵣ:")
        epsilon_row.addWidget(epsilon_label, LABEL_STRETCH)
        epsilon_row.addWidget(self.epsilon_r_spinbox, WIDGET_STRETCH)
        epsilon_row.addWidget(epsilon_info, INFO_TAG_STRETCH)
        layout.addRow(epsilon_row)

        self.lambda_tf_spinbox = QDoubleSpinBox()
        self.lambda_tf_spinbox.setRange(MIN_LAMBDA_TF, MAX_LAMBDA_TF)
        self.lambda_tf_spinbox.setDecimals(LAMBDA_TF_DECIMALS)
        self.lambda_tf_spinbox.setSingleStep(LAMBDA_TF_STEP)
        lambda_info = InfoTagWidget("lambda_TF is the Thomas-Fermi screening length in nm.")
        lambda_row = QHBoxLayout()
        lambda_label = QLabel("λ_TF [nm]:")
        lambda_row.addWidget(lambda_label, LABEL_STRETCH)
        lambda_row.addWidget(self.lambda_tf_spinbox, WIDGET_STRETCH)
        lambda_row.addWidget(lambda_info, INFO_TAG_STRETCH)
        layout.addRow(lambda_row)

        self.mu_minus_spinbox = QDoubleSpinBox()
        self.mu_minus_spinbox.setRange(MIN_MU_MINUS, MAX_MU_MINUS)
        self.mu_minus_spinbox.setDecimals(MU_MINUS_DECIMALS)
        self.mu_minus_spinbox.setSingleStep(MU_MINUS_STEP)
        mu_info = InfoTagWidget(
            "μ_ is the energy difference between the Fermi Energy and the charge transition level (0/-) in eV."
        )
        mu_row = QHBoxLayout()
        mu_label = QLabel("μ_ [eV]:")
        mu_row.addWidget(mu_label, LABEL_STRETCH)
        mu_row.addWidget(self.mu_minus_spinbox, WIDGET_STRETCH)
        mu_row.addWidget(mu_info, INFO_TAG_STRETCH)
        layout.addRow(mu_row)

        group_box.add_layout(layout)
        return group_box

    def _create_gate_function_group(self) -> IconGroupBoxWidget:
        """Creates the group box for gate function settings.

        Returns:
            IconGroupBoxWidget: The group box containing all gate function settings.
        """
        group_box = IconGroupBoxWidget("Gate Function", self._icon_loader.load_icon("function"))
        layout = QFormLayout()
        layout.setSpacing(SETTINGS_FORM_SPACING)

        self.boolean_function_combo = QComboBox()
        for func_enum in BooleanFunction:
            icon = self._icon_loader.load_icon(
                f"gate-{func_enum.value.lower()}", color=self._icon_loader.get_icon_color()
            )
            self.boolean_function_combo.addItem(icon, func_enum.value)
        bool_info = InfoTagWidget(
            "The Boolean function that the SiDB layout is expected to implement. "
            "The operational domain plot will be generated based on this function."
        )
        bool_row = QHBoxLayout()
        bool_label = QLabel("Target Boolean Function:")
        bool_row.addWidget(bool_label, LABEL_STRETCH)
        bool_row.addWidget(self.boolean_function_combo, WIDGET_STRETCH)
        bool_row.addWidget(bool_info, INFO_TAG_STRETCH)
        layout.addRow(bool_row)

        self.input_signal_encoding_group = QButtonGroup(self)
        encoding_layout = QHBoxLayout()
        encoding_label = QLabel("Input Signal Encoding:")
        self.distance_encoding_radio = QRadioButton(InputSignalEncoding.DISTANCE.value)
        self.presence_encoding_radio = QRadioButton(InputSignalEncoding.PRESENCE.value)
        self.input_signal_encoding_group.addButton(self.distance_encoding_radio, id=0)
        self.input_signal_encoding_group.addButton(self.presence_encoding_radio, id=1)
        encoding_layout.addWidget(encoding_label, LABEL_STRETCH)
        encoding_layout.addWidget(self.distance_encoding_radio, RADIO_BUTTON_STRETCH)
        encoding_layout.addWidget(self.presence_encoding_radio, RADIO_BUTTON_STRETCH)
        encoding_info = InfoTagWidget(
            "Encoding method used for placing the perturbers that represent the input signals.\n"
            "Distance Encoding: Input signals are encoded by the distance of the perturber (0 = far, 1 = close).\n"
            "Presence Encoding: Input signals are encoded by the presence of the perturber (0 = absence, 1 = presence)."
        )
        encoding_layout.addWidget(encoding_info, INFO_TAG_STRETCH)
        layout.addRow(encoding_layout)

        group_box.add_layout(layout)
        return group_box

    def _create_operational_domain_group(self) -> IconGroupBoxWidget:
        """Creates the group box for operational domain settings.

        Returns:
            IconGroupBoxWidget: The group box containing all operational domain settings.
        """
        group_box = IconGroupBoxWidget(
            "Operational Domain Calculation", self._icon_loader.load_icon("chart-scatter-plot")
        )
        main_op_layout = QVBoxLayout()
        main_op_layout.setSpacing(SETTINGS_SECTION_SPACING)

        form_layout = QFormLayout()
        form_layout.setSpacing(SETTINGS_FORM_SPACING)

        self.algorithm_combo = QComboBox()
        for a in OperationalDomainAlgorithm:
            self.algorithm_combo.addItem(a.value)
        algo_info = InfoTagWidget(
            "Grid Search evaluates every point. Random Sampling draws points across the grid.\n"
            "Adaptive Sampling starts across the grid, then concentrates on operational regions.\n"
            "Flood Fill explores connected regions. Contour Tracing follows their boundaries in 2D or 3D."
        )
        algo_row = QHBoxLayout()
        algo_label = QLabel("Algorithm:")
        algo_row.addWidget(algo_label, LABEL_STRETCH)
        algo_row.addWidget(self.algorithm_combo, WIDGET_STRETCH)
        algo_row.addWidget(algo_info, INFO_TAG_STRETCH)
        form_layout.addRow(algo_row)

        self.random_samples_spinbox = QSpinBox()
        self.random_samples_spinbox.setRange(MIN_RANDOM_SAMPLES, MAX_RANDOM_SAMPLES)
        self.random_samples_spinbox.setSingleStep(RANDOM_SAMPLES_STEP)
        random_info = InfoTagWidget(
            "Random and Adaptive Sampling use this budget for the whole search. "
            "Flood Fill and Contour Tracing use it to find starting points."
        )
        random_row = QHBoxLayout()
        random_label = QLabel("Random Samples:")
        random_row.addWidget(random_label, LABEL_STRETCH)
        random_row.addWidget(self.random_samples_spinbox, WIDGET_STRETCH)
        random_row.addWidget(random_info, INFO_TAG_STRETCH)
        form_layout.addRow(random_row)

        self.seed_edit = QLineEdit()
        self.seed_edit.setValidator(_SeedValidator(self.seed_edit))
        self.seed_edit.setPlaceholderText("Random each run")
        self.seed_edit.setToolTip("Enter a whole number to repeat sample selection with the same settings.")
        form_layout.addRow("Sampling seed:", self.seed_edit)

        self.operational_condition_group = QButtonGroup(self)
        op_condition_layout = QHBoxLayout()
        op_condition_label = QLabel("Operational Condition:")
        self.tolerate_kinks_radio = QRadioButton(OperationalCondition.TOLERATE_KINKS.value)
        self.reject_kinks_radio = QRadioButton(OperationalCondition.REJECT_KINKS.value)
        self.operational_condition_group.addButton(self.tolerate_kinks_radio, id=0)
        self.operational_condition_group.addButton(self.reject_kinks_radio, id=1)
        op_condition_layout.addWidget(op_condition_label, LABEL_STRETCH)
        op_condition_layout.addWidget(self.tolerate_kinks_radio, RADIO_BUTTON_STRETCH)
        op_condition_layout.addWidget(self.reject_kinks_radio, RADIO_BUTTON_STRETCH)
        op_condition_info = InfoTagWidget(
            "Condition to decide if a layout is considered operational or "
            "non-operational at any given parameter point.\n"
            "Tolerate Kinks: The layout is considered operational even if a wire "
            "exhibits kink states as long as the output BDL pair is in the correct logic state.\n"
            "Reject Kinks: The layout is considered non-operational if any wire exhibits kink states."
        )
        op_condition_layout.addWidget(op_condition_info, INFO_TAG_STRETCH)
        form_layout.addRow(op_condition_layout)

        self.critical_temperature_checkbox = QCheckBox("Critical temperature")
        self.critical_temperature_checkbox.setToolTip(
            "Calculate the critical temperature in kelvin at each operational parameter point."
        )
        form_layout.addRow("Figure of merit:", self.critical_temperature_checkbox)

        self.confidence_spinbox = QDoubleSpinBox()
        self.confidence_spinbox.setDecimals(6)
        self.confidence_spinbox.setRange(0.000001, 0.999999)
        self.confidence_spinbox.setSingleStep(0.001)
        self.confidence_spinbox.setToolTip("Required probability of a correct output, strictly between 0 and 1.")
        form_layout.addRow("Confidence level:", self.confidence_spinbox)
        self.temperature_spinbox = QDoubleSpinBox()
        self.temperature_spinbox.setRange(0, 100000)
        self.temperature_spinbox.setSuffix(" K")
        self.temperature_spinbox.setToolTip("Highest temperature to test. Results at this limit may be higher.")
        form_layout.addRow("Maximum temperature:", self.temperature_spinbox)

        main_op_layout.addLayout(form_layout)

        sweep_group_box = QGroupBox("Parameter Sweep Settings")
        sweep_main_layout = QVBoxLayout(sweep_group_box)

        self.x_sweep_widget_container, self._x_param_combo, self._x_range_selector_widget = (
            self._create_sweep_dimension_ui("X")
        )
        sweep_main_layout.addWidget(self.x_sweep_widget_container)
        self.y_sweep_widget_container, self._y_param_combo, self._y_range_selector_widget = (
            self._create_sweep_dimension_ui("Y")
        )
        sweep_main_layout.addWidget(self.y_sweep_widget_container)
        self.z_sweep_widget_container, self._z_param_combo, self._z_range_selector_widget = (
            self._create_sweep_dimension_ui("Z", include_none_option=True)
        )
        sweep_main_layout.addWidget(self.z_sweep_widget_container)

        sweep_group_box.setLayout(sweep_main_layout)
        main_op_layout.addWidget(sweep_group_box)

        group_box.add_layout(main_op_layout)
        return group_box

    @staticmethod
    def _create_sweep_dimension_ui(
        dimension: str, *, include_none_option: bool = False
    ) -> tuple[QWidget, QComboBox, RangeSelectorWidget]:
        """Creates a widget for a sweep dimension (X, Y, or Z) with parameter selection and range selector.

        Args:
            dimension: The sweep dimension label ("X", "Y", or "Z").
            include_none_option: Whether to include the "None" option for Z.

        Returns:
            A tuple containing the container widget, parameter combo box, and range selector.
        """
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SWEEP_DIM_SPACING)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(SWEEP_DIM_SPACING)

        dim_label = QLabel(f"{dimension}-Axis:")
        row.addWidget(dim_label, SWEEP_DIM_LABEL_STRETCH)

        param_combo = QComboBox()
        param_combo_items = [
            (SweepDimension.EPSILON_R, "εᵣ"),
            (SweepDimension.LAMBDA_TF, "λ_TF [nm]"),
            (SweepDimension.MU_MINUS, "μ_ [eV]"),
        ]
        if include_none_option:
            param_combo.addItem("None", SweepDimension.NONE.value)
        for dim, label in param_combo_items:
            param_combo.addItem(label, dim.value)
        row.addWidget(param_combo, SWEEP_DIM_COMBO_STRETCH)

        row.addStretch(1)

        log_checkbox = QCheckBox("Log Scale", container)
        row.addWidget(log_checkbox, SWEEP_DIM_LOG_CHECKBOX_STRETCH)

        log_info = InfoTagWidget(
            "Enable logarithmic scaling for this sweep dimension (only if min/max > 0 and not in 3D mode)."
        )
        row.addWidget(log_info, INFO_TAG_STRETCH)

        layout.addLayout(row)
        range_selector = RangeSelectorWidget(log_scale_checkbox=log_checkbox)
        layout.addWidget(range_selector)

        return container, param_combo, range_selector

    def _initialize_signal_blocked_widgets(self) -> None:
        """Track the specific input widgets that must ignore signals during UI repopulation."""
        self._signal_blocked_widgets = (
            self.engine_combo,
            self.epsilon_r_spinbox,
            self.lambda_tf_spinbox,
            self.mu_minus_spinbox,
            self.boolean_function_combo,
            self.distance_encoding_radio,
            self.presence_encoding_radio,
            self.algorithm_combo,
            self.random_samples_spinbox,
            self.seed_edit,
            self.confidence_spinbox,
            self.temperature_spinbox,
            self.critical_temperature_checkbox,
            self.tolerate_kinks_radio,
            self.reject_kinks_radio,
            self._x_param_combo,
            self._y_param_combo,
            self._z_param_combo,
            self._x_range_selector_widget,
            self._y_range_selector_widget,
            self._z_range_selector_widget,
        )

    def _connect_ui_to_vm(self) -> None:
        """Connects UI element signals to ViewModel slots."""
        self.engine_combo.currentTextChanged.connect(self._vm.set_engine)
        self.epsilon_r_spinbox.valueChanged.connect(self._vm.set_physical_param_epsilon_r)
        self.lambda_tf_spinbox.valueChanged.connect(self._vm.set_physical_param_lambda_tf)
        self.mu_minus_spinbox.valueChanged.connect(self._vm.set_physical_param_mu_minus)

        self.boolean_function_combo.currentTextChanged.connect(self._vm.set_boolean_function)
        self.input_signal_encoding_group.buttonClicked.connect(self._on_input_signal_encoding_toggled)

        self.critical_temperature_checkbox.toggled.connect(self._vm.set_critical_temperature)
        self.seed_edit.textChanged.connect(self._vm.set_seed)
        self.confidence_spinbox.valueChanged.connect(self._vm.set_confidence_level)
        self.temperature_spinbox.valueChanged.connect(self._vm.set_max_temperature)
        self.algorithm_combo.currentTextChanged.connect(self._vm.set_algorithm)
        self.random_samples_spinbox.valueChanged.connect(self._vm.set_random_samples)
        self.operational_condition_group.buttonClicked.connect(self._on_operational_condition_toggled)

        self._connect_sweep("x", self._x_param_combo, self._x_range_selector_widget)
        self._connect_sweep("y", self._y_param_combo, self._y_range_selector_widget)
        self._connect_sweep("z", self._z_param_combo, self._z_range_selector_widget)

    def _connect_sweep(self, axis: Literal["x", "y", "z"], combo: QComboBox, selector: RangeSelectorWidget) -> None:
        combo.currentIndexChanged.connect(lambda index: self._vm.set_sweep_parameter(axis, combo.itemData(index)))
        selector.min_value_changed.connect(partial(self._vm.set_sweep_field, axis, "min_val"))
        selector.max_value_changed.connect(partial(self._vm.set_sweep_field, axis, "max_val"))
        selector.step_value_changed.connect(partial(self._vm.set_sweep_field, axis, "step_size"))
        selector.log_scale_toggled.connect(partial(self._vm.set_sweep_field, axis, "scale"))

    def _on_input_signal_encoding_toggled(self, button: QAbstractButton) -> None:
        """Forward the selected input-signal encoding when a radio button becomes checked."""
        encoding = (
            InputSignalEncoding.DISTANCE
            if self.input_signal_encoding_group.id(button) == 0
            else InputSignalEncoding.PRESENCE
        )
        self._vm.set_input_signal_encoding(encoding.value)

    def _on_operational_condition_toggled(self, button: QAbstractButton) -> None:
        """Forward the selected operational condition when a radio button becomes checked."""
        condition = (
            OperationalCondition.TOLERATE_KINKS
            if self.operational_condition_group.id(button) == 0
            else OperationalCondition.REJECT_KINKS
        )
        self._vm.set_operational_condition(condition.value)

    def _apply_styles(self) -> None:
        """Applies stylesheets for a consistent look and feel using theme constants."""
        theme_colors = get_theme_colors()
        button_bg_color_name = BUTTON_BG_COLOR.name()
        button_text_color_name = BUTTON_TEXT_COLOR.name()

        self.setStyleSheet(f"""
            QPushButton#runButton {{
                background-color: {button_bg_color_name};
                color: {button_text_color_name};
                border: none;
                padding: {BUTTON_PADDING_VERTICAL}px {BUTTON_PADDING_HORIZONTAL}px;
                border-radius: {BUTTON_BORDER_RADIUS}px;
                font-size: {FONT_SIZE_BUTTON}pt;
                font-weight: bold;
            }}
            QPushButton#runButton:hover:enabled {{
                background-color: {BUTTON_BG_COLOR.lighter(BUTTON_HOVER_LIGHTER).name()};
            }}
            QPushButton#runButton:pressed:enabled {{
                background-color: {BUTTON_BG_COLOR.darker(BUTTON_PRESSED_DARKER).name()};
            }}
            QPushButton#runButton:disabled {{
                background-color: {BUTTON_BG_COLOR.darker(BUTTON_DISABLED_DARKER).name()};
                color: {theme_colors["text_disabled"].name()};
            }}
        """)

    @pyqtSlot(ApplicationSettingsModel)
    def populate_settings(self, settings_model: ApplicationSettingsModel) -> None:
        """Populates the UI controls with values from the ApplicationSettingsModel.

        Args:
            settings_model: The settings model to populate from.
        """
        with ExitStack() as blockers:
            for widget in self._signal_blocked_widgets:
                blockers.enter_context(QSignalBlocker(widget))
            # Physical Simulation
            self.engine_combo.setCurrentText(settings_model.physical_simulation.engine.value)
            self.epsilon_r_spinbox.setValue(settings_model.physical_simulation.epsilon_r)
            self.lambda_tf_spinbox.setValue(settings_model.physical_simulation.lambda_tf)
            self.mu_minus_spinbox.setValue(settings_model.physical_simulation.mu_minus)

            # Gate Function
            self.boolean_function_combo.setCurrentText(settings_model.gate_function.boolean_function.value)
            if settings_model.gate_function.input_signal_encoding == InputSignalEncoding.DISTANCE:
                self.distance_encoding_radio.setChecked(True)
            else:
                self.presence_encoding_radio.setChecked(True)

            # Operational Domain
            op_domain_settings = settings_model.operational_domain
            self.critical_temperature_checkbox.setChecked(op_domain_settings.critical_temperature)
            self.algorithm_combo.setCurrentText(op_domain_settings.algorithm.value)
            sampling = op_domain_settings.algorithm != OperationalDomainAlgorithm.GRID_SEARCH
            self.random_samples_spinbox.setValue(op_domain_settings.random_samples)
            self.random_samples_spinbox.setEnabled(sampling)
            self.seed_edit.setEnabled(sampling)
            seed = op_domain_settings.seed
            seed_text = "" if seed is None else str(seed)
            if self.seed_edit.text() != seed_text:
                self.seed_edit.setText(seed_text)
            self.confidence_spinbox.setEnabled(op_domain_settings.critical_temperature)
            self.confidence_spinbox.setValue(op_domain_settings.confidence_level)
            self.temperature_spinbox.setEnabled(op_domain_settings.critical_temperature)
            self.temperature_spinbox.setValue(op_domain_settings.max_temperature)

            swept = op_domain_settings.swept_dimensions
            self.epsilon_r_spinbox.setEnabled(SweepDimension.EPSILON_R not in swept)
            self.lambda_tf_spinbox.setEnabled(SweepDimension.LAMBDA_TF not in swept)
            self.mu_minus_spinbox.setEnabled(SweepDimension.MU_MINUS not in swept)

            if op_domain_settings.operational_condition == OperationalCondition.TOLERATE_KINKS:
                self.tolerate_kinks_radio.setChecked(True)
            else:
                self.reject_kinks_radio.setChecked(True)

            # Sweep Parameters
            self._populate_sweep_dimension_ui(
                self._x_param_combo, self._x_range_selector_widget, op_domain_settings.x_sweep, op_domain_settings
            )
            self._populate_sweep_dimension_ui(
                self._y_param_combo, self._y_range_selector_widget, op_domain_settings.y_sweep, op_domain_settings
            )
            self._populate_sweep_dimension_ui(
                self._z_param_combo, self._z_range_selector_widget, op_domain_settings.z_sweep, op_domain_settings
            )

    @staticmethod
    def _set_option_enabled(combo: QComboBox, index: int, *, enabled: bool) -> None:
        """Update a row in the combo box's standard item model."""
        model = combo.model()
        if isinstance(model, QStandardItemModel):
            item = model.item(index)
            if item is not None:
                item.setEnabled(enabled)

    def _populate_sweep_dimension_ui(
        self,
        param_combo: QComboBox,
        range_selector: RangeSelectorWidget,
        sweep_model: SweepDimensionModel,
        domain: OperationalDomainSettingsModel,
    ) -> None:
        """Show the selected dimension and the range allowed for this axis."""
        dimension = sweep_model.dimension
        param_combo.setCurrentIndex(param_combo.findData(dimension.value))
        occupied = domain.swept_dimensions - {dimension}
        for index in range(param_combo.count()):
            self._set_option_enabled(param_combo, index, enabled=param_combo.itemData(index) not in occupied)
        self._configure_range_selector_for_dimension(range_selector, dimension)
        range_selector.set_values(
            sweep_model.parameter_range.min_val,
            sweep_model.parameter_range.max_val,
            sweep_model.parameter_range.step_size,
        )

        range_selector.set_log_scale_checked(checked=sweep_model.parameter_range.scale == AxisScale.LOGARITHMIC)

        range_selector.setEnabled(dimension != SweepDimension.NONE)
        range_selector.set_log_scale_enabled(enabled=domain.allows_log_scale(sweep_model))
        range_selector.min_spinbox.setMaximum(sweep_model.parameter_range.max_val)
        range_selector.max_spinbox.setMinimum(sweep_model.parameter_range.min_val)

    @staticmethod
    def _configure_range_selector_for_dimension(selector: RangeSelectorWidget, dimension: SweepDimension) -> None:
        """Configures the min/max/step ranges and decimals of a RangeSelectorWidget.

        Args:
            selector: The RangeSelectorWidget to configure.
            dimension: The SweepDimension to use for configuration.
        """
        if dimension == SweepDimension.MU_MINUS:
            selector.set_spinbox_ranges(
                min_val_range=(-2.0, 2.0), max_val_range=(-2.0, 2.0), step_val_range=(0.0001, 1.0)
            )
            selector.set_spinbox_decimals(min_decimals=2, max_decimals=2, step_decimals=4)
            selector.set_spinbox_single_steps(min_step=0.01, max_step=0.01, step_step=0.001)
        elif dimension == SweepDimension.NONE:
            selector.set_spinbox_ranges(min_val_range=(0.0, 0.0), max_val_range=(0.0, 0.0), step_val_range=(0.0, 0.0))
            selector.set_spinbox_decimals(min_decimals=1, max_decimals=1, step_decimals=1)
            selector.set_spinbox_single_steps(min_step=0.0, max_step=0.0, step_step=0.0)
        else:  # EPSILON_R, LAMBDA_TF
            selector.set_spinbox_ranges(
                min_val_range=(0.1, 100.0), max_val_range=(0.1, 100.0), step_val_range=(0.01, 10.0)
            )
            selector.set_spinbox_decimals(min_decimals=2, max_decimals=2, step_decimals=2)
            selector.set_spinbox_single_steps(min_step=0.1, max_step=0.1, step_step=0.01)
