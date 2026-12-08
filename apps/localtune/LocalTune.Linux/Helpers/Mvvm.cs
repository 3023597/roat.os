using System.ComponentModel;
using System.Runtime.CompilerServices;
using System.Windows.Input;

namespace LocalTune.Helpers;

public abstract class ObservableObject : INotifyPropertyChanged
{
    public event PropertyChangedEventHandler? PropertyChanged;

    protected bool Set<T>(ref T field, T value, [CallerMemberName] string? name = null)
    {
        if (EqualityComparer<T>.Default.Equals(field, value)) return false;
        field = value;
        PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(name));
        return true;
    }

    protected void Raise([CallerMemberName] string? name = null) =>
        PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(name));
}

/// <summary>
/// Wie unter Windows; statt WPFs CommandManager fragt die Oberfläche CanExecute über <see cref="RequeryAll"/> neu ab
/// (das Fenster ruft es nach Eingaben und zweimal pro Sekunde auf).
/// </summary>
public sealed class RelayCommand : ICommand
{
    private static event EventHandler? RequerySuggested;
    private readonly Action<object?> _execute;
    private readonly Func<object?, bool>? _canExecute;

    public RelayCommand(Action execute, Func<bool>? canExecute = null)
        : this(_ => execute(), canExecute == null ? null : _ => canExecute()) { }

    public RelayCommand(Action<object?> execute, Func<object?, bool>? canExecute = null)
    {
        _execute = execute;
        _canExecute = canExecute;
    }

    public bool CanExecute(object? parameter) => _canExecute?.Invoke(parameter) ?? true;
    public void Execute(object? parameter) => _execute(parameter);

    public event EventHandler? CanExecuteChanged
    {
        add { if (_canExecute != null) RequerySuggested += value; }
        remove { if (_canExecute != null) RequerySuggested -= value; }
    }

    public static void RequeryAll() => RequerySuggested?.Invoke(null, EventArgs.Empty);
}
