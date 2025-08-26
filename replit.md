# Overview

This is a **Google-Only Bulk Index Checker** that focuses exclusively on Google search for maximum accuracy. Users can upload text files with unlimited URLs and get 100% accurate indexing results. The system uses multiple Google search strategies (site:, exact URL, inurl:) with Playwright browser automation to verify indexing status. Features real-time progress monitoring, CSV export, and pure Google-focused verification for reliable results.

# User Preferences

Preferred communication style: Simple, everyday language.

# System Architecture

## Frontend Architecture
- **Framework**: Traditional server-rendered Flask templates with Bootstrap for styling
- **Real-time Updates**: Server-Sent Events (SSE) for live progress tracking during URL checking
- **UI Components**: 
  - File upload interface for URL lists (TXT format)
  - Real-time progress monitoring with log display
  - Results visualization and CSV download functionality
  - Admin panel for configuration management
- **Styling**: Bootstrap dark theme with custom CSS for specialized components like log containers

## Backend Architecture
- **Framework**: Flask web application with async/await support for concurrent operations
- **Core Processing**: Asynchronous URL checking using Playwright for headless browser automation
- **Threading Model**: Background processing with global state management for progress tracking
- **File Handling**: 
  - Secure file uploads with validation
  - Structured directory organization (uploads/, results/, logs/)
  - CSV export functionality for results
- **Authentication**: Optional password protection via environment variables

## Google-Only Search Strategy
- **Pure Google Focus**: Exclusively uses Google search engine for maximum accuracy
- **Multiple Search Methods**: 
  - Primary site: domain searches
  - Exact URL matching with quotes
  - Inurl: domain verification
  - Path-specific searches when applicable
- **Enhanced Result Analysis**: 
  - Detects "no results" indicators in Google responses
  - Counts actual search results with domain/URL relevance checking
  - Conservative confidence scoring (67% threshold for HIGH confidence)
- **Anti-Detection Features**:
  - Multiple user agents rotation
  - Random delays (0.8-2.0 seconds)
  - Google consent dialog handling
  - Resource blocking for speed (images, ads, tracking)

## Data Processing Pipeline
- **Input**: Text files with URLs (one per line, comments supported)
- **Processing**: Concurrent async checking with configurable delays and retry logic
- **Output**: Structured results with indexing status, confidence scores, and detailed metrics
- **Storage**: File-based storage for uploads, results, and processing logs

## Configuration Management
- **Environment Variables**: Used for sensitive settings like access passwords
- **Runtime Configuration**: Adjustable parameters for delays, timeouts, and processing behavior
- **Directory Structure**: Automatic creation of required directories on startup

# External Dependencies

## Core Web Framework
- **Flask**: Primary web framework for HTTP handling and template rendering
- **Werkzeug**: WSGI utilities and secure filename handling

## Browser Automation
- **Playwright**: Headless browser automation for Google search queries
- **Chromium**: Browser engine for realistic web scraping

## HTML Parsing and Analysis
- **BeautifulSoup4**: HTML parsing for search result analysis
- **lxml**: Fast XML/HTML parsing backend
- **Regular Expressions**: Pattern matching for result count extraction

## Frontend Libraries (CDN)
- **Bootstrap**: UI framework for responsive design and dark theme
- **Font Awesome**: Icon library for UI elements
- **Bootstrap JavaScript**: Interactive components and modal functionality

## Data Processing
- **CSV**: Built-in Python module for results export
- **Pathlib**: Modern file system path handling
- **JSON**: Data serialization for progress tracking and configuration

## Infrastructure
- **Environment Variables**: Configuration management for deployment
- **File System**: Local storage for uploads, results, and logs
- **Threading**: Background processing for concurrent URL checking
- **Logging**: Comprehensive logging system for debugging and monitoring