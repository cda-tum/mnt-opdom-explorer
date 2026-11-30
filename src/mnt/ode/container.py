"""Compose the services and view models for one desktop application."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PyQt6.QtCore import QThreadPool

from .services import LayoutVisualizationService, SQDFileService
from .utils import IconLoader, get_theme_colors
from .viewmodels import MainWindowViewModel, OperationalDomainViewModel, WelcomeViewModel

if TYPE_CHECKING:
    from .models import ApplicationSettingsModel, LayoutModel, OperationalDomainPlotOptions


class ServiceContainer:
    """Own the application's services and its background workers."""

    def __init__(self) -> None:
        """Create application-scoped dependencies after QApplication starts."""
        self.sqd_file_service = SQDFileService()
        self.layout_viz_service = LayoutVisualizationService()
        self.icon_loader = IconLoader()
        self.thread_pool = QThreadPool()

    def create_main_window_viewmodel(self) -> MainWindowViewModel:
        """Compose the file-loading, settings, preview and simulation workflows.

        Returns:
            The view model for the main application window.
        """
        return MainWindowViewModel(
            welcome_viewmodel=WelcomeViewModel(),
            sqd_file_service=self.sqd_file_service,
            layout_viz_service=self.layout_viz_service,
            create_operational_domain_viewmodel=self.create_operational_domain_viewmodel,
            thread_pool=self.thread_pool,
        )

    def create_operational_domain_viewmodel(
        self,
        layout: LayoutModel,
        settings: ApplicationSettingsModel,
        plot_options: OperationalDomainPlotOptions,
    ) -> OperationalDomainViewModel:
        """Apply the current desktop palette when creating a simulation session.

        Returns:
            The result view model for this layout and settings snapshot.
        """
        palette = get_theme_colors()
        text = palette["text_primary"].name()
        options = plot_options.model_copy(
            update={
                "background_color": palette["background_primary"].name(),
                "axes_color": text,
                "label_color": text,
                "title_color": text,
            }
        )
        return OperationalDomainViewModel(
            layout_model=layout,
            settings=settings,
            plot_options=options,
            thread_pool=self.thread_pool,
        )
