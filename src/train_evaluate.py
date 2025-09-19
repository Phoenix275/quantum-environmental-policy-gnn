"""
Training and Evaluation Script for Quantum-Inspired GNN
ICA3PP 2025 Research Implementation
"""

import torch
import torch.nn as nn
import torch.optim as optim
from torch_geometric.data import DataLoader
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_squared_error, r2_score, mean_absolute_error
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
import time
import json
from multiprocessing import Pool
import psutil
import memory_profiler

from quantum_inspired_gnn import (
    QuantumInspiredGNN, ParallelPolicyAnalyzer,
    benchmark_parallel_performance, parallel_policy_simulation
)

def train_model(model, train_loader, val_loader, num_epochs=100, learning_rate=0.001):
    """Train the quantum-inspired GNN model"""
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    model = model.to(device)

    criterion = nn.MSELoss()
    optimizer = optim.Adam(model.parameters(), lr=learning_rate)
    scheduler = optim.lr_scheduler.ReduceLROnPlateau(optimizer, patience=10)

    train_losses = []
    val_losses = []
    training_times = []

    print(f"Training on device: {device}")
    print(f"Number of trainable parameters: {sum(p.numel() for p in model.parameters() if p.requires_grad)}")

    for epoch in range(num_epochs):
        start_time = time.time()

        # Training phase
        model.train()
        total_train_loss = 0

        for batch in train_loader:
            batch = batch.to(device)
            optimizer.zero_grad()

            # Forward pass
            predictions = model(batch)
            loss = criterion(predictions.squeeze(), batch.y)

            # Backward pass
            loss.backward()
            optimizer.step()

            total_train_loss += loss.item()

        # Validation phase
        model.eval()
        total_val_loss = 0

        with torch.no_grad():
            for batch in val_loader:
                batch = batch.to(device)
                predictions = model(batch)
                loss = criterion(predictions.squeeze(), batch.y)
                total_val_loss += loss.item()

        avg_train_loss = total_train_loss / len(train_loader)
        avg_val_loss = total_val_loss / len(val_loader)

        train_losses.append(avg_train_loss)
        val_losses.append(avg_val_loss)

        epoch_time = time.time() - start_time
        training_times.append(epoch_time)

        scheduler.step(avg_val_loss)

        if epoch % 10 == 0:
            print(f"Epoch {epoch:3d} | Train Loss: {avg_train_loss:.4f} | "
                  f"Val Loss: {avg_val_loss:.4f} | Time: {epoch_time:.2f}s")

    return {
        'train_losses': train_losses,
        'val_losses': val_losses,
        'training_times': training_times
    }

def evaluate_model(model, test_loader):
    """Evaluate the trained model"""
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    model = model.to(device)
    model.eval()

    predictions = []
    targets = []
    inference_times = []

    with torch.no_grad():
        for batch in test_loader:
            batch = batch.to(device)

            start_time = time.time()
            pred = model(batch)
            inference_time = time.time() - start_time

            predictions.extend(pred.squeeze().cpu().numpy())
            targets.extend(batch.y.cpu().numpy())
            inference_times.append(inference_time)

    predictions = np.array(predictions)
    targets = np.array(targets)

    # Calculate metrics
    mse = mean_squared_error(targets, predictions)
    mae = mean_absolute_error(targets, predictions)
    r2 = r2_score(targets, predictions)

    return {
        'predictions': predictions,
        'targets': targets,
        'mse': mse,
        'mae': mae,
        'r2': r2,
        'avg_inference_time': np.mean(inference_times)
    }

def parallel_scalability_analysis():
    """Analyze scalability of parallel algorithms"""
    print("Running parallel scalability analysis...")

    # Test parallel policy simulation with different parameters
    policy_params = np.random.uniform(0.1, 1.0, 100)
    simulation_counts = [1000, 5000, 10000, 50000]

    results = []

    for num_sims in simulation_counts:
        start_time = time.time()
        parallel_results = parallel_policy_simulation(policy_params, num_sims)
        end_time = time.time()

        memory_usage = psutil.virtual_memory().percent

        results.append({
            'num_simulations': num_sims,
            'execution_time': end_time - start_time,
            'memory_usage': memory_usage,
            'throughput': num_sims / (end_time - start_time)
        })

        print(f"Simulations: {num_sims:5d} | Time: {end_time - start_time:6.2f}s | "
              f"Throughput: {num_sims / (end_time - start_time):8.1f} sims/s")

    return pd.DataFrame(results)

def create_performance_visualizations(training_history, evaluation_results, scalability_results):
    """Create comprehensive performance visualizations"""

    # Set up the plotting style
    plt.style.use('seaborn-v0_8')
    fig = plt.figure(figsize=(20, 15))

    # 1. Training Loss Curves
    ax1 = plt.subplot(3, 4, 1)
    epochs = range(len(training_history['train_losses']))
    plt.plot(epochs, training_history['train_losses'], label='Training Loss', linewidth=2)
    plt.plot(epochs, training_history['val_losses'], label='Validation Loss', linewidth=2)
    plt.xlabel('Epoch')
    plt.ylabel('Loss')
    plt.title('Training and Validation Loss')
    plt.legend()
    plt.grid(True, alpha=0.3)

    # 2. Training Time per Epoch
    ax2 = plt.subplot(3, 4, 2)
    plt.plot(epochs, training_history['training_times'], color='orange', linewidth=2)
    plt.xlabel('Epoch')
    plt.ylabel('Time (seconds)')
    plt.title('Training Time per Epoch')
    plt.grid(True, alpha=0.3)

    # 3. Prediction vs Ground Truth
    ax3 = plt.subplot(3, 4, 3)
    plt.scatter(evaluation_results['targets'], evaluation_results['predictions'],
                alpha=0.6, s=30)
    plt.plot([0, max(evaluation_results['targets'])], [0, max(evaluation_results['targets'])],
             'r--', linewidth=2)
    plt.xlabel('Ground Truth')
    plt.ylabel('Predictions')
    plt.title(f'Prediction Accuracy (R² = {evaluation_results["r2"]:.3f})')
    plt.grid(True, alpha=0.3)

    # 4. Residual Analysis
    ax4 = plt.subplot(3, 4, 4)
    residuals = evaluation_results['predictions'] - evaluation_results['targets']
    plt.scatter(evaluation_results['predictions'], residuals, alpha=0.6, s=30)
    plt.axhline(y=0, color='r', linestyle='--', linewidth=2)
    plt.xlabel('Predictions')
    plt.ylabel('Residuals')
    plt.title('Residual Analysis')
    plt.grid(True, alpha=0.3)

    # 5. Parallel Scalability - Execution Time
    ax5 = plt.subplot(3, 4, 5)
    plt.plot(scalability_results['num_simulations'], scalability_results['execution_time'],
             marker='o', linewidth=2, markersize=8)
    plt.xlabel('Number of Simulations')
    plt.ylabel('Execution Time (seconds)')
    plt.title('Scalability: Execution Time')
    plt.grid(True, alpha=0.3)

    # 6. Parallel Scalability - Throughput
    ax6 = plt.subplot(3, 4, 6)
    plt.plot(scalability_results['num_simulations'], scalability_results['throughput'],
             marker='s', color='green', linewidth=2, markersize=8)
    plt.xlabel('Number of Simulations')
    plt.ylabel('Throughput (simulations/second)')
    plt.title('Scalability: Throughput')
    plt.grid(True, alpha=0.3)

    # 7. Memory Usage
    ax7 = plt.subplot(3, 4, 7)
    plt.plot(scalability_results['num_simulations'], scalability_results['memory_usage'],
             marker='^', color='red', linewidth=2, markersize=8)
    plt.xlabel('Number of Simulations')
    plt.ylabel('Memory Usage (%)')
    plt.title('Memory Usage vs Scale')
    plt.grid(True, alpha=0.3)

    # 8. Error Distribution
    ax8 = plt.subplot(3, 4, 8)
    plt.hist(residuals, bins=30, alpha=0.7, edgecolor='black')
    plt.xlabel('Residual Value')
    plt.ylabel('Frequency')
    plt.title('Error Distribution')
    plt.grid(True, alpha=0.3)

    # 9. Model Performance Metrics Summary
    ax9 = plt.subplot(3, 4, 9)
    metrics = ['MSE', 'MAE', 'R²']
    values = [evaluation_results['mse'], evaluation_results['mae'], evaluation_results['r2']]
    colors = ['skyblue', 'lightcoral', 'lightgreen']
    bars = plt.bar(metrics, values, color=colors, edgecolor='black', linewidth=1)
    plt.title('Model Performance Metrics')
    plt.ylabel('Value')
    for bar, value in zip(bars, values):
        plt.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.01,
                f'{value:.3f}', ha='center', va='bottom', fontweight='bold')

    # 10. Training Progress Heatmap
    ax10 = plt.subplot(3, 4, 10)
    loss_matrix = np.array([training_history['train_losses'], training_history['val_losses']])
    sns.heatmap(loss_matrix, yticklabels=['Train', 'Validation'],
                xticklabels=[f'{i*10}' for i in range(0, len(epochs), len(epochs)//10)],
                cmap='viridis', ax=ax10)
    plt.title('Loss Evolution Heatmap')

    # 11. Efficiency Analysis
    ax11 = plt.subplot(3, 4, 11)
    efficiency = scalability_results['throughput'] / scalability_results['throughput'].iloc[0]
    plt.plot(scalability_results['num_simulations'], efficiency,
             marker='D', color='purple', linewidth=2, markersize=8)
    plt.axhline(y=1, color='gray', linestyle='--', alpha=0.7)
    plt.xlabel('Number of Simulations')
    plt.ylabel('Relative Efficiency')
    plt.title('Parallel Efficiency')
    plt.grid(True, alpha=0.3)

    # 12. System Resource Utilization
    ax12 = plt.subplot(3, 4, 12)
    cpu_count = psutil.cpu_count()
    utilization_data = {
        'CPU Cores': cpu_count,
        'Memory (GB)': psutil.virtual_memory().total / (1024**3),
        'Peak Memory Usage (%)': scalability_results['memory_usage'].max()
    }

    labels = list(utilization_data.keys())
    values = list(utilization_data.values())
    colors = ['gold', 'silver', 'bronze']

    bars = plt.bar(labels, values, color=colors, edgecolor='black', linewidth=1)
    plt.title('System Resource Overview')
    plt.ylabel('Value')
    for bar, value in zip(bars, values):
        plt.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.01,
                f'{value:.1f}', ha='center', va='bottom', fontweight='bold')

    plt.tight_layout(pad=3.0)
    plt.savefig('/Users/tegh/Documents/ICA3PP 2025/performance_analysis.png', dpi=300, bbox_inches='tight')
    plt.show()

def main():
    """Main execution function"""
    print("Quantum-Inspired Parallel GNN for Environmental Policy Cascade Prediction")
    print("=" * 80)

    # Initialize analyzer and generate data
    print("Initializing parallel policy analyzer...")
    analyzer = ParallelPolicyAnalyzer()

    print("Generating policy scenarios...")
    scenarios = analyzer.generate_policy_scenarios(1000)

    print("Creating graph neural network data...")
    graph_data = analyzer.create_graph_data(scenarios)

    # Split data
    train_data, temp_data = train_test_split(graph_data, test_size=0.4, random_state=42)
    val_data, test_data = train_test_split(temp_data, test_size=0.5, random_state=42)

    # Create data loaders
    train_loader = DataLoader(train_data, batch_size=32, shuffle=True)
    val_loader = DataLoader(val_data, batch_size=32, shuffle=False)
    test_loader = DataLoader(test_data, batch_size=32, shuffle=False)

    print(f"Dataset sizes - Train: {len(train_data)}, Val: {len(val_data)}, Test: {len(test_data)}")

    # Initialize and train model
    model = QuantumInspiredGNN(num_features=8, hidden_dim=128)

    print("Training quantum-inspired GNN...")
    training_history = train_model(model, train_loader, val_loader, num_epochs=50)

    print("Evaluating model performance...")
    evaluation_results = evaluate_model(model, test_loader)

    print("Running parallel scalability analysis...")
    scalability_results = parallel_scalability_analysis()

    # Generate performance benchmark
    print("Benchmarking parallel performance...")
    benchmark_results = benchmark_parallel_performance()

    # Create visualizations
    print("Creating performance visualizations...")
    create_performance_visualizations(training_history, evaluation_results, scalability_results)

    # Save results
    results_summary = {
        'model_performance': {
            'mse': float(evaluation_results['mse']),
            'mae': float(evaluation_results['mae']),
            'r2': float(evaluation_results['r2']),
            'avg_inference_time': float(evaluation_results['avg_inference_time'])
        },
        'training_metrics': {
            'final_train_loss': training_history['train_losses'][-1],
            'final_val_loss': training_history['val_losses'][-1],
            'avg_epoch_time': np.mean(training_history['training_times'])
        },
        'scalability_metrics': {
            'max_throughput': float(scalability_results['throughput'].max()),
            'peak_memory_usage': float(scalability_results['memory_usage'].max()),
            'scalability_factor': float(scalability_results['throughput'].iloc[-1] / scalability_results['throughput'].iloc[0])
        }
    }

    with open('/Users/tegh/Documents/ICA3PP 2025/results_summary.json', 'w') as f:
        json.dump(results_summary, f, indent=2)

    # Save detailed results
    benchmark_results.to_csv('/Users/tegh/Documents/ICA3PP 2025/benchmark_results.csv', index=False)
    scalability_results.to_csv('/Users/tegh/Documents/ICA3PP 2025/scalability_results.csv', index=False)

    print("\nExperiment completed successfully!")
    print(f"Model Performance - MSE: {evaluation_results['mse']:.4f}, "
          f"MAE: {evaluation_results['mae']:.4f}, R²: {evaluation_results['r2']:.4f}")
    print(f"Peak Throughput: {scalability_results['throughput'].max():.1f} simulations/second")
    print(f"Results saved to /Users/tegh/Documents/ICA3PP 2025/")

if __name__ == "__main__":
    main()