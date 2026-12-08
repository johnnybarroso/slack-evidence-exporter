# Platform scope

Shared Flutter interface targets Android and Web in automated CI. Desktop and iOS runners are planned; platform capture functionality must be implemented with native APIs and validated individually. Android Slack capture requires a native AccessibilityService and a foreground notification action, not merely Flutter UI.
