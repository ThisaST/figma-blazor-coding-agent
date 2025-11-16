# Sample Blazor WebAssembly App with MudBlazor

This is a sample Blazor WebAssembly application configured with MudBlazor components, ready for testing with your Figma-to-Blazor agent.

## What's Included

- **Blazor WebAssembly** (.NET 10.0)
- **MudBlazor** (v8.14.0) - Material Design component library
- **Demo Page** - Showcases various MudBlazor components

## Running the App

```bash
cd SampleBlazorApp
dotnet run
```

The app will be available at `https://localhost:5001` (or the port shown in the console).

## Pages

- **Home** - Default landing page
- **Counter** - Simple counter demo
- **Weather** - Weather forecast demo
- **Demo** - MudBlazor components showcase including:
  - Buttons (Primary, Secondary, Outlined)
  - Text Fields (Standard, Filled)
  - Cards
  - Chips
  - Switches & Checkboxes
  - Data Tables

## Testing with Figma

You can now use your Figma-to-Blazor agent to:

1. Extract design components from your Figma design system
2. Map them to MudBlazor components
3. Generate Blazor pages that integrate with this app
4. Test the generated components in the `/demo` page or create new pages

## Project Structure

```
SampleBlazorApp/
├── Components/
│   └── Pages/          # Razor pages
├── Layout/             # Layout components
├── wwwroot/            # Static files
├── Program.cs          # App configuration
└── _Imports.razor      # Global using statements
```

## Next Steps

1. Run your Figma-to-Blazor agent
2. Point it to this project directory
3. Generate components from your Figma design
4. The generated components will use MudBlazor and integrate seamlessly
